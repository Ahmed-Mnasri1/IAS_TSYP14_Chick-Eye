import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../models/history_point.dart';
import '../services/farm_repository.dart';

class HistoryScreen extends StatefulWidget {
  const HistoryScreen({super.key, required this.repo});

  final FarmRepository repo;

  @override
  State<HistoryScreen> createState() => _HistoryScreenState();
}

class _HistoryScreenState extends State<HistoryScreen> {
  /// 5-minute points: 6 h or 24 h.
  int _points = 72;
  late Future<List<HistoryPoint>> _data = _load();

  Future<List<HistoryPoint>> _load() => widget.repo.history(limit: _points);

  void _reload() => setState(() => _data = _load());

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.all(8),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              SegmentedButton<int>(
                segments: const [
                  ButtonSegment(value: 72, label: Text('6 h')),
                  ButtonSegment(value: 288, label: Text('24 h')),
                ],
                selected: {_points},
                onSelectionChanged: (v) {
                  _points = v.first;
                  _reload();
                },
              ),
              IconButton(
                  tooltip: 'Refresh',
                  icon: const Icon(Icons.refresh),
                  onPressed: _reload),
            ],
          ),
        ),
        Expanded(
          child: FutureBuilder<List<HistoryPoint>>(
            future: _data,
            builder: (context, snap) {
              if (snap.hasError) {
                return const Center(child: Text('Could not load the history.'));
              }
              final points = snap.data;
              if (points == null) {
                return const Center(child: CircularProgressIndicator());
              }
              if (points.isEmpty) {
                return const Center(child: Text('No history yet.'));
              }
              return ListView(
                padding: const EdgeInsets.symmetric(horizontal: 12),
                children: [
                  _Chart('Temperature (°C)', points, (p) => p.tMean),
                  _Chart('Humidity (%)', points, (p) => p.rhMean),
                  _Chart('Fan (%)', points, (p) => p.fanMean),
                ],
              );
            },
          ),
        ),
      ],
    );
  }
}

class _Chart extends StatelessWidget {
  const _Chart(this.title, this.points, this.value);

  final String title;
  final List<HistoryPoint> points;
  final double? Function(HistoryPoint) value;

  @override
  Widget build(BuildContext context) {
    final spots = [
      for (final p in points)
        value(p) == null
            ? FlSpot.nullSpot
            : FlSpot(p.start.millisecondsSinceEpoch.toDouble(), value(p)!),
    ];
    final first = points.first.start.millisecondsSinceEpoch.toDouble();
    final last = points.last.start.millisecondsSinceEpoch.toDouble();
    return Padding(
      padding: const EdgeInsets.only(bottom: 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(title, style: Theme.of(context).textTheme.titleSmall),
          const SizedBox(height: 8),
          SizedBox(
            height: 160,
            child: LineChart(LineChartData(
              lineBarsData: [
                LineChartBarData(
                  spots: spots,
                  dotData: const FlDotData(show: false),
                  color: Theme.of(context).colorScheme.primary,
                ),
              ],
              titlesData: FlTitlesData(
                topTitles: const AxisTitles(),
                rightTitles: const AxisTitles(),
                leftTitles: const AxisTitles(
                    sideTitles: SideTitles(showTitles: true, reservedSize: 40)),
                bottomTitles: AxisTitles(
                  sideTitles: SideTitles(
                    showTitles: true,
                    reservedSize: 28,
                    // at least 1 ms, for a single point
                    interval: ((last - first) / 3).clamp(1, double.infinity),
                    getTitlesWidget: (x, meta) => SideTitleWidget(
                      meta: meta,
                      child: Text(
                        DateFormat('HH:mm').format(
                            DateTime.fromMillisecondsSinceEpoch(x.toInt())
                                .toLocal()),
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                    ),
                  ),
                ),
              ),
            )),
          ),
        ],
      ),
    );
  }
}
