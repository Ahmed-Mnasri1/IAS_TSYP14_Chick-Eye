import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import '../l10n/l10n.dart';
import '../models/history_point.dart';
import '../services/farm_data.dart';
import '../theme/app_theme.dart';
import '../widgets/feedback_states.dart';
import '../widgets/why_sheet.dart';

enum HistoryRange {
  h6(72),
  h24(288),
  d7(0);

  const HistoryRange(this.points);

  String label(AppLocalizations l) => switch (this) {
        HistoryRange.h6 => l.range6h,
        HistoryRange.h24 => l.range24h,
        HistoryRange.d7 => l.range7d,
      };

  /// 5-minute points. Zero means the week, which is sampled to save reads.
  final int points;
}

class HistoryScreen extends StatefulWidget {
  const HistoryScreen({
    super.key,
    required this.repo,
    required this.clock,
    this.currentBand,
  });

  final FarmData repo;
  final DateTime Function() clock;

  /// Shades the chart for old points that did not record their own band.
  final List<double>? currentBand;

  @override
  State<HistoryScreen> createState() => _HistoryScreenState();
}

class _HistoryScreenState extends State<HistoryScreen> {
  HistoryRange _range = HistoryRange.h6;
  late Future<List<HistoryPoint>> _data = _load();

  Future<List<HistoryPoint>> _load() => _range == HistoryRange.d7
      ? widget.repo.historySampled(now: widget.clock(), span: const Duration(days: 7))
      : widget.repo.history(limit: _range.points);

  Future<void> _reload() {
    final next = _load();
    setState(() {
      _data = next;
    });
    return next.then<void>((_) {}, onError: (Object _) {});
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l;
    return Column(
      children: [
        Padding(
          padding: const EdgeInsetsDirectional.fromSTEB(Insets.l, Insets.m, Insets.s, Insets.xs),
          child: Row(
            children: [
              Expanded(
                child: SegmentedButton<HistoryRange>(
                  showSelectedIcon: false,
                  style: const ButtonStyle(
                      minimumSize: WidgetStatePropertyAll(Size(0, minTouchTarget - 8))),
                  segments: [
                    for (final r in HistoryRange.values)
                      ButtonSegment(value: r, label: Text(r.label(l))),
                  ],
                  selected: {_range},
                  onSelectionChanged: (v) {
                    _range = v.first;
                    _reload();
                  },
                ),
              ),
              IconButton(
                tooltip: l.refresh,
                iconSize: 28,
                icon: const Icon(Icons.refresh),
                onPressed: _reload,
              ),
            ],
          ),
        ),
        Expanded(
          child: FutureBuilder<List<HistoryPoint>>(
            future: _data,
            builder: (context, snap) {
              if (snap.connectionState == ConnectionState.waiting) {
                return const SkeletonGroup(heights: [216, 216, 216]);
              }
              final points = snap.data;
              return RefreshIndicator(
                onRefresh: _reload,
                child: switch (points) {
                  _ when snap.hasError => CenteredScroll(
                      child: EmptyState(
                        icon: Icons.cloud_off,
                        severity: Severity.warning,
                        title: l.historyFailed,
                        message: l.historyFailedMessage,
                      ),
                    ),
                  null || [] => CenteredScroll(
                      child: EmptyState(
                        icon: Icons.show_chart,
                        title: l.noHistory,
                        message: l.noHistoryMessage,
                      ),
                    ),
                  final data => _Charts(data, _range, widget.currentBand),
                },
              );
            },
          ),
        ),
      ],
    );
  }
}

class _Charts extends StatelessWidget {
  const _Charts(this.points, this.range, this.band);

  final List<HistoryPoint> points;
  final HistoryRange range;
  final List<double>? band;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final info = context.status.tone(Severity.info).color;
    final warn = context.status.tone(Severity.warning).color;
    const gap = SizedBox(height: Insets.m);
    final withBand = points.where((p) => (p.bandLow ?? band?[0]) != null && p.tMean != null).toList();
    final inBand = withBand.where((p) {
      final lo = p.bandLow ?? band![0], hi = p.bandHigh ?? band![1];
      return p.tMean! >= lo && p.tMean! <= hi;
    }).length;
    final hasVision = points.any((p) => p.activity != null || p.huddling != null);
    final l = context.l;
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.all(Insets.l),
      children: [
        if (withBand.isNotEmpty) ...[
          _InBandSummary(pct: inBand / withBand.length, span: range.label(l)),
          gap,
        ],
        TrendChart(
          title: l.chartTemperature,
          unit: l.celsius,
          points: points,
          range: range,
          color: colors.primary,
          value: (p) => p.tMean,
          bandLow: (p) => p.bandLow ?? band?[0],
          bandHigh: (p) => p.bandHigh ?? band?[1],
        ),
        gap,
        TrendChart(title: l.humidity, unit: '%', points: points, range: range, color: info, value: (p) => p.rhMean),
        gap,
        TrendChart(
          title: l.fan,
          unit: '%',
          points: points,
          range: range,
          color: colors.tertiary,
          value: (p) => p.fanMean,
          fixedRange: const (0, 100),
        ),
        if (hasVision) ...[
          gap,
          TrendChart(
            title: l.chartActivity,
            unit: '%',
            points: points,
            range: range,
            color: colors.secondary,
            value: (p) => p.activity == null ? null : p.activity! * 100,
            fixedRange: const (0, 100),
          ),
          gap,
          TrendChart(
            title: l.chartHuddling,
            unit: '%',
            points: points,
            range: range,
            color: warn,
            value: (p) => p.huddling == null ? null : p.huddling! * 100,
            fixedRange: const (0, 100),
          ),
        ],
        if (points.any((p) => p.changed && p.why != null)) ...[
          gap,
          _FanDecisions(points),
        ],
        const SizedBox(height: Insets.s),
        Text(l.chartHelp,
            style: Theme.of(context).textTheme.bodySmall, textAlign: TextAlign.center),
      ],
    );
  }
}

/// The fan's stage changes in the shown period, newest first, each with its "Why?".
class _FanDecisions extends StatelessWidget {
  const _FanDecisions(this.points);

  final List<HistoryPoint> points;

  static const _max = 12;

  @override
  Widget build(BuildContext context) {
    final l = context.l;
    final text = Theme.of(context).textTheme;
    final entries = points.where((p) => p.changed && p.why != null).toList().reversed.take(_max).toList();
    return Card(
      key: const Key('fan_decisions'),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(Insets.l, Insets.l, Insets.s, Insets.s),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(l.fanDecisions, style: text.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
            for (final p in entries)
              Row(
                key: Key('fan_decision_${p.start.millisecondsSinceEpoch}'),
                children: [
                  Expanded(
                    child: Text(l.dateTime(p.start), style: text.bodyMedium),
                  ),
                  Text('${p.why!.fanPct?.toStringAsFixed(0) ?? '--'} %',
                      style: text.titleSmall?.copyWith(fontWeight: FontWeight.w800, fontFeatures: tabularFigures)),
                  const SizedBox(width: Insets.s),
                  WhyButton(why: p.why, at: p.start, compact: true),
                ],
              ),
          ],
        ),
      ),
    );
  }
}

class _InBandSummary extends StatelessWidget {
  const _InBandSummary({required this.pct, required this.span});

  final double pct;
  final String span;

  @override
  Widget build(BuildContext context) {
    final sev = pct >= 0.9 ? Severity.ok : pct >= 0.7 ? Severity.warning : Severity.critical;
    final tone = context.status.tone(sev);
    final text = Theme.of(context).textTheme;
    return Card(
      key: const Key('in_band_summary'),
      color: tone.container,
      child: Padding(
        padding: const EdgeInsets.all(Insets.l),
        child: Row(children: [
          SizedBox(
            width: 56,
            height: 56,
            child: Stack(fit: StackFit.expand, children: [
              CircularProgressIndicator(
                value: pct,
                strokeWidth: 6,
                color: tone.color,
                backgroundColor: tone.color.withValues(alpha: 0.2),
              ),
              Center(
                child: Text('${(pct * 100).round()}%',
                    style: text.labelLarge?.copyWith(fontWeight: FontWeight.w800, color: tone.onContainer)),
              ),
            ]),
          ),
          const SizedBox(width: Insets.l),
          Expanded(
            child: Text(context.l.inBandSummary('${(pct * 100).round()}', span),
                style: text.bodyLarge?.copyWith(color: tone.onContainer, fontWeight: FontWeight.w600)),
          ),
        ]),
      ),
    );
  }
}

class TrendChart extends StatefulWidget {
  const TrendChart({
    super.key,
    required this.title,
    required this.unit,
    required this.points,
    required this.range,
    required this.color,
    required this.value,
    this.bandLow,
    this.bandHigh,
    this.fixedRange,
  });

  final String title;
  final String unit;
  final List<HistoryPoint> points;
  final HistoryRange range;
  final Color color;
  final double? Function(HistoryPoint) value;
  final double? Function(HistoryPoint)? bandLow;
  final double? Function(HistoryPoint)? bandHigh;
  final (double, double)? fixedRange;

  @override
  State<TrendChart> createState() => _TrendChartState();
}

class _TrendChartState extends State<TrendChart> {
  final _zoom = TransformationController();
  bool _zoomed = false;

  String get title => widget.title;
  String get unit => widget.unit;
  List<HistoryPoint> get points => widget.points;
  HistoryRange get range => widget.range;
  Color get color => widget.color;
  double? Function(HistoryPoint) get value => widget.value;
  double? Function(HistoryPoint)? get bandLow => widget.bandLow;
  double? Function(HistoryPoint)? get bandHigh => widget.bandHigh;
  (double, double)? get fixedRange => widget.fixedRange;

  @override
  void initState() {
    super.initState();
    _zoom.addListener(() {
      final z = _zoom.value.getMaxScaleOnAxis() > 1.01;
      if (z != _zoomed) setState(() => _zoomed = z);
    });
  }

  @override
  void dispose() {
    _zoom.dispose();
    super.dispose();
  }

  void _scale(double f) {
    final m = _zoom.value.clone()..scaleByDouble(f, 1, 1, 1);
    final s = m.getMaxScaleOnAxis();
    _zoom.value = s < 1 ? Matrix4.identity() : m;
  }

  double _x(HistoryPoint p) => p.start.millisecondsSinceEpoch.toDouble();

  /// Round steps for the time axis. A short history falls back to a third of what it covers.
  double _timeStep(double spanMs) {
    final hours = switch (range) {
      HistoryRange.h6 => 2,
      HistoryRange.h24 => 6,
      HistoryRange.d7 => 48,
    };
    final step = hours * 3600e3;
    return spanMs >= 1.5 * step ? step : (spanMs / 3).clamp(1, double.infinity);
  }

  List<FlSpot> _spots(double? Function(HistoryPoint) f) => [
        for (final p in points)
          f(p) == null ? FlSpot.nullSpot : FlSpot(_x(p), f(p)!),
      ];

  LineChartBarData _edge(List<FlSpot> spots) => LineChartBarData(
      spots: spots, barWidth: 0, color: Colors.transparent, dotData: const FlDotData(show: false));

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;
    final small = theme.textTheme.bodySmall;
    final ok = context.status.tone(Severity.ok).color;
    final l = context.l;
    final hasBand = bandLow != null && points.any((p) => bandLow!(p) != null);
    final bars = [
      if (hasBand) _edge(_spots(bandLow!)),
      if (hasBand) _edge(_spots(bandHigh!)),
      LineChartBarData(
        spots: _spots(value),
        color: color,
        barWidth: 3,
        isStrokeCapRound: true,
        dotData: const FlDotData(show: false),
      ),
    ];
    final mainBar = bars.length - 1;
    final seen = [
      for (final p in points) ...[
        value(p),
        if (hasBand) bandLow!(p),
        if (hasBand) bandHigh!(p),
      ],
    ].whereType<double>();
    final minY = fixedRange?.$1 ?? (seen.isEmpty ? 0.0 : seen.reduce((a, b) => a < b ? a : b) - 1).floorToDouble();
    final maxY = fixedRange?.$2 ?? (seen.isEmpty ? 1.0 : seen.reduce((a, b) => a > b ? a : b) + 1).ceilToDouble();
    final first = _x(points.first);
    final last = _x(points.last);
    final timePattern = range == HistoryRange.d7 ? 'd MMM' : 'HH:mm';
    String at(double x) => l.dateTime(DateTime.fromMillisecondsSinceEpoch(x.toInt()));
    final vals = points.map(value).whereType<double>().toList();
    final stats = vals.isEmpty
        ? null
        : (
            min: vals.reduce((a, b) => a < b ? a : b),
            mean: vals.reduce((a, b) => a + b) / vals.length,
            max: vals.reduce((a, b) => a > b ? a : b),
          );

    return Card(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(Insets.l, Insets.l, Insets.l, Insets.s),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              Expanded(
                child: Text('$title ($unit)',
                    overflow: TextOverflow.ellipsis,
                    style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
              ),
              if (hasBand) ...[
                Container(
                  width: 14,
                  height: 14,
                  decoration: BoxDecoration(
                    color: ok.withValues(alpha: 0.25),
                    borderRadius: BorderRadius.circular(Insets.xs),
                  ),
                ),
                const SizedBox(width: Insets.xs),
                Text(l.targetBand, style: small),
              ],
              IconButton(
                tooltip: l.zoomIn,
                visualDensity: VisualDensity.compact,
                icon: const Icon(Icons.zoom_in),
                onPressed: () => _scale(1.6),
              ),
              IconButton(
                tooltip: l.resetZoom,
                visualDensity: VisualDensity.compact,
                icon: const Icon(Icons.zoom_out_map),
                onPressed: _zoomed ? () => _zoom.value = Matrix4.identity() : null,
              ),
            ]),
            if (stats != null)
              Text(
                l.chartStats(stats.min.toStringAsFixed(1), stats.mean.toStringAsFixed(1),
                    stats.max.toStringAsFixed(1), unit),
                style: small?.copyWith(fontFeatures: tabularFigures),
              ),
            const SizedBox(height: Insets.m),
            SizedBox(
              height: 160,
              child: LineChart(
                transformationConfig: FlTransformationConfig(
                  scaleAxis: FlScaleAxis.horizontal,
                  minScale: 1,
                  maxScale: 12,
                  transformationController: _zoom,
                ),
                LineChartData(
                minY: minY,
                maxY: maxY,
                lineBarsData: bars,
                betweenBarsData: [
                  if (hasBand) BetweenBarsData(fromIndex: 0, toIndex: 1, color: ok.withValues(alpha: 0.2)),
                ],
                borderData: FlBorderData(show: false),
                gridData: FlGridData(
                  drawVerticalLine: false,
                  getDrawingHorizontalLine: (_) =>
                      FlLine(color: colors.outlineVariant.withValues(alpha: 0.5), strokeWidth: 1),
                ),
                lineTouchData: LineTouchData(
                  getTouchedSpotIndicator: (bar, indexes) => [
                    for (final _ in indexes)
                      bar.barWidth == 0
                          ? null
                          : TouchedSpotIndicatorData(
                              FlLine(color: color.withValues(alpha: 0.5), strokeWidth: 2),
                              const FlDotData(show: true),
                            ),
                  ],
                  touchTooltipData: LineTouchTooltipData(
                    fitInsideHorizontally: true,
                    fitInsideVertically: true,
                    getTooltipColor: (_) => colors.inverseSurface,
                    getTooltipItems: (spots) => [
                      for (final s in spots)
                        s.barIndex != mainBar
                            ? null
                            : LineTooltipItem(
                                '${s.y.toStringAsFixed(1)} $unit\n${at(s.x)}',
                                TextStyle(
                                    color: colors.onInverseSurface,
                                    fontFamily: theme.textTheme.bodyMedium?.fontFamily,
                                    fontFamilyFallback: theme.textTheme.bodyMedium?.fontFamilyFallback,
                                    fontWeight: FontWeight.w700),
                              ),
                    ],
                  ),
                ),
                titlesData: FlTitlesData(
                  topTitles: const AxisTitles(),
                  rightTitles: const AxisTitles(),
                  leftTitles: const AxisTitles(
                      sideTitles: SideTitles(
                          showTitles: true, reservedSize: 40, minIncluded: false, maxIncluded: false)),
                  bottomTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 28,
                      minIncluded: false,
                      maxIncluded: false,
                      interval: _timeStep(last - first),
                      getTitlesWidget: (x, meta) => SideTitleWidget(
                        meta: meta,
                        child: Text(
                          l.date(timePattern, DateTime.fromMillisecondsSinceEpoch(x.toInt())),
                          style: small,
                        ),
                      ),
                    ),
                  ),
                ),
              )),
            ),
          ],
        ),
      ),
    );
  }
}

