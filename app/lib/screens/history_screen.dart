import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../models/history_point.dart';
import '../services/farm_repository.dart';
import '../theme/app_theme.dart';
import '../widgets/feedback_states.dart';

enum HistoryRange {
  h6('6 h', 72),
  h24('24 h', 288),
  d7('7 d', 0);

  const HistoryRange(this.label, this.points);

  final String label;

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

  final FarmRepository repo;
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
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(Insets.l, Insets.m, Insets.s, Insets.xs),
          child: Row(
            children: [
              Expanded(
                child: SegmentedButton<HistoryRange>(
                  showSelectedIcon: false,
                  style: const ButtonStyle(
                      minimumSize: WidgetStatePropertyAll(Size(0, minTouchTarget - 8))),
                  segments: [
                    for (final r in HistoryRange.values)
                      ButtonSegment(value: r, label: Text(r.label)),
                  ],
                  selected: {_range},
                  onSelectionChanged: (v) {
                    _range = v.first;
                    _reload();
                  },
                ),
              ),
              IconButton(
                tooltip: 'Refresh',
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
                  _ when snap.hasError => const CenteredScroll(
                      child: EmptyState(
                        icon: Icons.cloud_off,
                        severity: Severity.warning,
                        title: 'Could not load the history',
                        message: 'Check the connection, then pull down to try again.',
                      ),
                    ),
                  null || [] => const CenteredScroll(
                      child: EmptyState(
                        icon: Icons.show_chart,
                        title: 'No history yet',
                        message: 'The farm saves a point every 5 minutes. Check back soon.',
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
    const gap = SizedBox(height: Insets.m);
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.all(Insets.l),
      children: [
        TrendChart(
          title: 'Temperature',
          unit: '°C',
          points: points,
          range: range,
          color: colors.primary,
          value: (p) => p.tMean,
          bandLow: (p) => p.bandLow ?? band?[0],
          bandHigh: (p) => p.bandHigh ?? band?[1],
        ),
        gap,
        TrendChart(title: 'Humidity', unit: '%', points: points, range: range, color: info, value: (p) => p.rhMean),
        gap,
        TrendChart(
          title: 'Fan',
          unit: '%',
          points: points,
          range: range,
          color: colors.tertiary,
          value: (p) => p.fanMean,
          fixedRange: const (0, 100),
        ),
      ],
    );
  }
}

class TrendChart extends StatelessWidget {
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
    final timeFormat = DateFormat(range == HistoryRange.d7 ? 'd MMM' : 'HH:mm');
    final detailFormat = DateFormat('d MMM HH:mm');
    String at(double x) => detailFormat.format(DateTime.fromMillisecondsSinceEpoch(x.toInt()).toLocal());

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
                Text('Target band', style: small),
              ],
            ]),
            const SizedBox(height: Insets.m),
            SizedBox(
              height: 160,
              child: LineChart(LineChartData(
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
                                    fontFamily: 'Manrope',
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
                          timeFormat.format(DateTime.fromMillisecondsSinceEpoch(x.toInt()).toLocal()),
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
