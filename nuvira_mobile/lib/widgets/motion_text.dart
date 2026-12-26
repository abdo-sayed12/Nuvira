import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/scheduler.dart';

/// Splits a string into the units the animation moves. Arabic letters join, so
/// an Arabic string is animated word by word; anything else animates per
/// character, like the site's AnimatedWaveText.
bool _hasArabic(String text) => RegExp(r'[\u0600-\u06FF]').hasMatch(text);

List<String> _unitsFor(String text) {
  if (_hasArabic(text)) return text.split(' ');
  return text.split('');
}

double _clamp01(num value) => value.clamp(0.0, 1.0).toDouble();

/// Delay between two units, kept small enough that a long line still finishes
/// inside the entrance animation.
double _step(int count) => math.min(0.035, 0.5 / math.max(1, count));

WrapAlignment _wrapAlignment(TextAlign align) {
  switch (align) {
    case TextAlign.center:
      return WrapAlignment.center;
    case TextAlign.end:
    case TextAlign.right:
      return WrapAlignment.end;
    default:
      return WrapAlignment.start;
  }
}

/// The site's AnimatedWaveText: every unit springs in from above with a
/// staggered delay, then the whole line keeps a slow, offset bob.
class WaveText extends StatefulWidget {
  final String text;
  final TextStyle? style;
  final TextAlign textAlign;
  final Duration entranceDelay;
  final double bobAmplitude;
  final double bobDegrees;

  const WaveText({
    super.key,
    required this.text,
    this.style,
    this.textAlign = TextAlign.start,
    this.entranceDelay = Duration.zero,
    this.bobAmplitude = 4,
    this.bobDegrees = 0.8,
  });

  @override
  State<WaveText> createState() => _WaveTextState();
}

class _WaveTextState extends State<WaveText> with TickerProviderStateMixin {
  late final AnimationController _bob = AnimationController(
    vsync: this,
    duration: const Duration(seconds: 3),
  )..repeat();
  late final AnimationController _in =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 1150));

  @override
  void initState() {
    super.initState();
    if (widget.entranceDelay == Duration.zero) {
      _in.forward();
    } else {
      Future<void>.delayed(widget.entranceDelay, () {
        if (mounted) _in.forward();
      });
    }
  }

  @override
  void dispose() {
    _bob.dispose();
    _in.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final units = _unitsFor(widget.text);
    final style = widget.style ?? const TextStyle();
    final gap = _hasArabic(widget.text) ? (style.fontSize ?? 16) * 0.24 : 0.0;
    return AnimatedBuilder(
      animation: Listenable.merge(<Listenable>[_bob, _in]),
      builder: (context, _) {
        final children = <Widget>[];
        for (var i = 0; i < units.length; i++) {
          final raw = _clamp01((_in.value - i * _step(units.length)) / 0.35);
          final t = Curves.easeOutBack.transform(raw);
          final phase = (_bob.value * 2 * math.pi) - (i * 0.1 * 2 * math.pi);
          final dy = math.sin(phase) * widget.bobAmplitude;
          final rot = math.sin(phase) * widget.bobDegrees * math.pi / 180;
          children.add(
            Opacity(
              opacity: raw,
              child: Transform.translate(
                offset: Offset(0, (1 - t) * -28 + dy),
                child: Transform.rotate(
                  angle: rot,
                  child: Transform.scale(
                    scale: 0.92 + 0.08 * t,
                    child: Text(
                      units[i] == ' ' ? '\u00a0' : units[i],
                      style: style,
                      textAlign: widget.textAlign,
                    ),
                  ),
                ),
              ),
            ),
          );
          if (i != units.length - 1 && gap > 0) {
            children.add(SizedBox(width: gap));
          }
        }
        return Wrap(
          alignment: _wrapAlignment(widget.textAlign),
          crossAxisAlignment: WrapCrossAlignment.center,
          children: children,
        );
      },
    );
  }
}

/// The site's WarpText: letters arrive one by one, then lean toward the finger
/// as it moves across them and settle back with a spring.
class WarpText extends StatefulWidget {
  final String text;
  final TextStyle? style;
  final Duration entranceDelay;
  final double strength;
  final double radius;
  final double maxDisplacement;

  const WarpText({
    super.key,
    required this.text,
    this.style,
    this.entranceDelay = Duration.zero,
    this.strength = 0.35,
    this.radius = 120,
    this.maxDisplacement = 12,
  });

  @override
  State<WarpText> createState() => _WarpTextState();
}

class _WarpTextState extends State<WarpText> with TickerProviderStateMixin {
  late final AnimationController _in =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 1150));
  late final Ticker _ticker = createTicker(_tick);

  final List<GlobalKey> _keys = <GlobalKey>[];
  late List<Offset> _offset;
  late List<Offset> _target;
  late List<double> _rot;
  late List<double> _rotTarget;
  late List<double> _scale;
  late List<double> _scaleTarget;

  Offset? _pointer;
  bool _active = false;

  @override
  void initState() {
    super.initState();
    final count = _unitsFor(widget.text).length;
    _offset = List<Offset>.filled(count, Offset.zero);
    _target = List<Offset>.filled(count, Offset.zero);
    _rot = List<double>.filled(count, 0);
    _rotTarget = List<double>.filled(count, 0);
    _scale = List<double>.filled(count, 1);
    _scaleTarget = List<double>.filled(count, 1);
    for (var i = 0; i < count; i++) {
      _keys.add(GlobalKey());
    }
    if (widget.entranceDelay == Duration.zero) {
      _in.forward();
    } else {
      Future<void>.delayed(widget.entranceDelay, () {
        if (mounted) _in.forward();
      });
    }
  }

  @override
  void dispose() {
    _ticker.dispose();
    _in.dispose();
    super.dispose();
  }

  void _computeTargets() {
    final box = context.findRenderObject();
    if (box is! RenderBox || _pointer == null || !_active) {
      _target = List<Offset>.filled(_target.length, Offset.zero);
      _rotTarget = List<double>.filled(_rotTarget.length, 0);
      _scaleTarget = List<double>.filled(_scaleTarget.length, 1);
      return;
    }
    final origin = box.localToGlobal(Offset.zero);
    for (var i = 0; i < _keys.length; i++) {
      final ctx = _keys[i].currentContext;
      final child = ctx?.findRenderObject();
      if (child is! RenderBox) continue;
      final center = child.localToGlobal(child.size.center(Offset.zero)) - origin;
      final dx = _pointer!.dx - center.dx;
      final dy = _pointer!.dy - center.dy;
      final distance = math.sqrt(dx * dx + dy * dy);
      final influence = (1 - distance / widget.radius).clamp(0.0, 1.0).toDouble();
      final falloff = influence * influence;
      final safe = math.max(distance, 1.0);
      final pull = math.min(widget.maxDisplacement, widget.strength * falloff * widget.maxDisplacement);
      _target[i] = Offset((dx / safe) * pull, (dy / safe) * pull * 0.72);
      _rotTarget[i] = (dx * 0.018 * falloff).clamp(-0.038, 0.038).toDouble();
      _scaleTarget[i] = 1 + 0.045 * falloff;
    }
  }

  void _tick(Duration _) {
    const response = 0.18;
    var settling = false;
    for (var i = 0; i < _offset.length; i++) {
      _offset[i] = _offset[i] + (_target[i] - _offset[i]) * response;
      _rot[i] = _rot[i] + (_rotTarget[i] - _rot[i]) * response;
      _scale[i] = _scale[i] + (_scaleTarget[i] - _scale[i]) * response;
      if ((_offset[i] - _target[i]).distance > 0.02 ||
          (_rot[i] - _rotTarget[i]).abs() > 0.002 ||
          (_scale[i] - _scaleTarget[i]).abs() > 0.002) {
        settling = true;
      }
    }
    if (mounted) setState(() {});
    if (!_active && !settling) {
      _ticker.stop();
    }
  }

  void _onPointer(Offset local, bool active) {
    setState(() {
      _pointer = local;
      _active = active;
    });
    _computeTargets();
    if (!_ticker.isActive) _ticker.start();
  }

  @override
  Widget build(BuildContext context) {
    final units = _unitsFor(widget.text);
    final style = widget.style ?? const TextStyle();
    final gap = _hasArabic(widget.text) ? (style.fontSize ?? 16) * 0.24 : 0.0;
    return Listener(
      onPointerDown: (e) => _onPointer(e.localPosition, true),
      onPointerMove: (e) => _onPointer(e.localPosition, true),
      onPointerUp: (_) => _onPointer(_pointer ?? Offset.zero, false),
      onPointerCancel: (_) => _onPointer(_pointer ?? Offset.zero, false),
      child: AnimatedBuilder(
        animation: _in,
        builder: (context, _) {
          final children = <Widget>[];
          for (var i = 0; i < units.length; i++) {
            final raw = _clamp01((_in.value - i * _step(units.length)) / 0.35);
            final t = Curves.easeOutCubic.transform(raw);
            final glow = (_offset[i].dx.abs() + _offset[i].dy.abs()).clamp(0.0, 12.0).toDouble();
            children.add(
              Opacity(
                opacity: raw,
                child: Transform.translate(
                  offset: Offset(0, (1 - t) * 20) + _offset[i],
                  child: Transform.rotate(
                    angle: _rot[i],
                    child: Transform.scale(
                      scale: _scale[i] * (0.97 + 0.03 * t),
                      child: Text(
                        units[i] == ' ' ? '\u00a0' : units[i],
                        key: _keys[i],
                        style: glow > 0.2
                            ? style.copyWith(
                                shadows: <Shadow>[
                                  Shadow(
                                    color: const Color(0xFF5EEAD4)
                                        .withOpacity((glow / 90).clamp(0.0, 0.5).toDouble()),
                                    blurRadius: glow,
                                  ),
                                ],
                              )
                            : style,
                      ),
                    ),
                  ),
                ),
              ),
            );
            if (i != units.length - 1 && gap > 0) {
              children.add(SizedBox(width: gap));
            }
          }
          return Wrap(
            crossAxisAlignment: WrapCrossAlignment.center,
            children: children,
          );
        },
      ),
    );
  }
}
