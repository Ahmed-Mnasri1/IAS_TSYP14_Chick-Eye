import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../l10n/l10n.dart';
import '../models/assistant.dart';
import '../models/farm_event.dart';
import '../models/weather.dart';
import '../models/zone_state.dart';
import '../services/link_status.dart';
import '../services/speaker.dart';
import '../theme/app_theme.dart';

/// Preset questions about the farm, answered from its live data and the fixed advice of
/// config/assistant.yaml. Read only: this screen is given no way to command the fan.
class AssistantScreen extends StatefulWidget {
  const AssistantScreen({
    super.key,
    required this.state,
    required this.link,
    required this.events,
    required this.weather,
    required this.now,
    this.recommendations,
    this.speaker,
  });

  final ZoneState? state;
  final LinkStatus link;
  final List<FarmEvent> events;
  final WeatherInfo? weather;
  final DateTime now;

  /// Loaded from the app's assets when not given (the tests give it).
  final Recommendations? recommendations;
  final Speaker? speaker;

  @override
  State<AssistantScreen> createState() => _AssistantScreenState();
}

class _AssistantScreenState extends State<AssistantScreen> {
  AssistantQuestion? _asked;
  Recommendations? _recs;
  late final Speaker _speaker = widget.speaker ?? DeviceSpeaker();
  bool _speaking = false;

  @override
  void initState() {
    super.initState();
    _recs = widget.recommendations;
    if (_recs == null) {
      Recommendations.load().then((r) {
        if (mounted) setState(() => _recs = r);
      }, onError: (Object e) => debugPrint('assistant advice not loaded: $e'));
    }
    _speaker.onDone = () {
      if (mounted) setState(() => _speaking = false);
    };
  }

  @override
  void dispose() {
    _speaker.onDone = null;
    if (_speaking) unawaited(_speaker.stop());
    super.dispose();
  }

  void _ask(AssistantQuestion q) {
    HapticFeedback.selectionClick();
    if (_speaking) unawaited(_stop());
    setState(() => _asked = q);
  }

  Future<void> _stop() async {
    await _speaker.stop();
    if (mounted) setState(() => _speaking = false);
  }

  Future<void> _read(AssistantAnswer a) async {
    final l = context.l;
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _speaking = true);
    final ok = await _speaker.speak(
        spokenText(l, '${questionLabel(l, a.question)}\n${a.text}'), l.isArabic ? 'ar' : 'en');
    if (!ok) {
      if (mounted) setState(() => _speaking = false);
      messenger.showSnackBar(SnackBar(content: Text(l.readAloudUnavailable)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = context.l;
    final text = Theme.of(context).textTheme;
    final colors = Theme.of(context).colorScheme;
    final recs = _recs;
    final asked = _asked;
    final answer = asked == null || recs == null
        ? null
        : Assistant(l, recs).answer(
            asked,
            state: widget.state,
            link: widget.link,
            events: widget.events,
            weather: widget.weather,
            now: widget.now,
          );
    return ListView(
      padding: const EdgeInsets.all(Insets.l),
      children: [
        Row(children: [
          Icon(Icons.support_agent, color: colors.primary),
          const SizedBox(width: Insets.s),
          Expanded(child: Text(l.assistantIntro, style: text.bodyMedium)),
        ]),
        const SizedBox(height: Insets.s),
        Align(
          alignment: AlignmentDirectional.centerStart,
          child: Chip(
            key: const Key('assistant_read_only'),
            avatar: const Icon(Icons.visibility_outlined, size: 18),
            label: Text(l.assistantReadOnly),
            visualDensity: VisualDensity.compact,
          ),
        ),
        const SizedBox(height: Insets.m),
        Wrap(
          spacing: Insets.s,
          runSpacing: Insets.s,
          children: [
            for (final q in AssistantQuestion.values)
              ChoiceChip(
                key: Key('ask_${q.name}'),
                label: Text(questionLabel(l, q)),
                selected: asked == q,
                onSelected: (_) => _ask(q),
              ),
          ],
        ),
        const SizedBox(height: Insets.l),
        if (asked == null)
          Text(l.assistantEmpty, style: text.bodyMedium?.copyWith(color: colors.onSurfaceVariant))
        else if (answer == null)
          Text(l.assistantLoading)
        else
          _AnswerCard(
            answer: answer,
            priorities: recs!.priorities,
            speaking: _speaking,
            onRead: () => _read(answer),
            onStop: _stop,
          ),
      ],
    );
  }
}

class _AnswerCard extends StatelessWidget {
  const _AnswerCard({
    required this.answer,
    required this.priorities,
    required this.speaking,
    required this.onRead,
    required this.onStop,
  });

  final AssistantAnswer answer;
  final Map<String, String> priorities;
  final bool speaking;
  final VoidCallback onRead;
  final VoidCallback onStop;

  Severity _tone(String situation) => switch (situation) {
        'all_clear' => Severity.ok,
        'too_hot' || 'too_cold' => Severity.warning,
        'no_data' => Severity.info,
        _ => switch (priorities[situation]) {
            'critical' => Severity.critical,
            'high' => Severity.warning,
            _ => Severity.info,
          },
      };

  @override
  Widget build(BuildContext context) {
    final l = context.l;
    final text = Theme.of(context).textTheme;
    return Card(
      key: const Key('answer_card'),
      child: Padding(
        padding: const EdgeInsets.all(Insets.l),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(children: [
              Expanded(
                child: Text(questionLabel(l, answer.question),
                    style: text.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
              ),
              IconButton.filledTonal(
                key: const Key('read_aloud'),
                tooltip: speaking ? l.stopReading : l.readAloud,
                icon: Icon(speaking ? Icons.stop : Icons.volume_up_outlined),
                onPressed: speaking ? onStop : onRead,
              ),
            ]),
            for (final line in answer.lines)
              Padding(
                padding: const EdgeInsets.only(top: Insets.s),
                child: Text(line, style: text.bodyLarge),
              ),
            for (final a in answer.advice) ...[
              const SizedBox(height: Insets.m),
              _AdviceView(a, _tone(a.situation)),
            ],
          ],
        ),
      ),
    );
  }
}

class _AdviceView extends StatelessWidget {
  const _AdviceView(this.block, this.severity);

  final AdviceBlock block;
  final Severity severity;

  @override
  Widget build(BuildContext context) {
    final tone = context.status.tone(severity);
    final text = Theme.of(context).textTheme;
    return Container(
      key: Key('advice_${block.situation}'),
      padding: const EdgeInsets.all(Insets.m),
      decoration: BoxDecoration(
        color: tone.container,
        borderRadius: BorderRadius.circular(Corners.control),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(block.title,
              style: text.titleSmall?.copyWith(color: tone.onContainer, fontWeight: FontWeight.w700)),
          for (final (i, step) in block.steps.indexed)
            Padding(
              padding: const EdgeInsets.only(top: Insets.xs),
              child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('${i + 1}. ', style: text.bodyMedium?.copyWith(color: tone.onContainer)),
                Expanded(child: Text(step, style: text.bodyMedium?.copyWith(color: tone.onContainer))),
              ]),
            ),
        ],
      ),
    );
  }
}
