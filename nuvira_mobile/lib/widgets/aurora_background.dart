import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/scheduler.dart';

/// Which page the aurora is behind. The site tints the same shader per page
/// (AuroraBackground.tsx: toneValues).
enum AuroraTone { home, sources, services, safety }

/// The website's aurora background, rebuilt for a phone.
///
/// The site runs a WebGL shader (frontend/src/components/AuroraBackground.tsx)
/// that draws four sine ribbons, their soft blooms, a sparse drifting starfield
/// and a vignette. A per-pixel shader is too heavy for a phone, so the same
/// curves are drawn as blurred strokes instead: the motion, the colours and the
/// proportions match the shader, and it stays smooth at 30-45fps.
class AnimatedAuroraBackground extends StatefulWidget {
  final Widget child;
  final AuroraTone tone;

  const AnimatedAuroraBackground({
    super.key,
    required this.child,
    this.tone = AuroraTone.home,
  });

  @override
  State<AnimatedAuroraBackground> createState() => _AnimatedAuroraBackgroundState();
}

class _AnimatedAuroraBackgroundState extends State<AnimatedAuroraBackground>
    with SingleTickerProviderStateMixin, WidgetsBindingObserver {
  late final Ticker _ticker = createTicker(_tick);
  final ValueNotifier<double> _seconds = ValueNotifier<double>(0);
  int _lastMicros = 0;
  /// Seconds of animation before the current ticker run, so pausing (background,
  /// keyboard, a stopped ticker) never jumps the ribbons back to the start.
  double _baseSeconds = 0;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _ticker.start();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    // A backgrounded app does not need to paint an aurora.
    final resumed = state == AppLifecycleState.resumed;
    if (resumed && !_ticker.isActive) {
      _lastMicros = 0;
      _ticker.start();
    } else if (!resumed && _ticker.isActive) {
      _baseSeconds += _lastMicros / 1000000;
      _lastMicros = 0;
      _ticker.stop();
    }
  }

  void _tick(Duration elapsed) {
    final micros = elapsed.inMicroseconds;
    if (_lastMicros == 0) {
      _lastMicros = micros;
      return;
    }
    // ~15fps: the ribbons drift far too slowly to need more, and this keeps the
    // background cheap while a list scrolls over it.
    if (micros - _lastMicros < 66000) return;
    _lastMicros = micros;
    _seconds.value = _baseSeconds + micros / 1000000;
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _ticker.dispose();
    _seconds.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Stack(
      children: <Widget>[
        Positioned.fill(
          child: RepaintBoundary(
            child: CustomPaint(
              painter: _AuroraPainter(seconds: _seconds, tone: widget.tone),
            ),
          ),
        ),
        widget.child,
      ],
    );
  }
}

class _RibbonSpec {
  final Offset offset;
  final double phase;
  final double amplitude;
  final double width;
  final double speed;
  final Color color;
  final double intensity;

  const _RibbonSpec({
    required this.offset,
    required this.phase,
    required this.amplitude,
    required this.width,
    required this.speed,
    required this.color,
    required this.intensity,
  });
}

class _AuroraPainter extends CustomPainter {
  final ValueNotifier<double> seconds;
  final AuroraTone tone;

  _AuroraPainter({required this.seconds, required this.tone}) : super(repaint: seconds);

  static const List<_RibbonSpec> _ribbons = <_RibbonSpec>[
    _RibbonSpec(
      offset: Offset(-0.04, 0.10),
      phase: 0.3,
      amplitude: 0.24,
      width: 0.004,
      speed: 0.75,
      color: Color(0xFF03D980),
      intensity: 1.0,
    ),
    _RibbonSpec(
      offset: Offset(0.02, -0.18),
      phase: 2.2,
      amplitude: 0.18,
      width: 0.003,
      speed: -0.58,
      color: Color(0xFF036BD1),
      intensity: 1.0,
    ),
    _RibbonSpec(
      offset: Offset(0.12, 0.02),
      phase: 4.6,
      amplitude: 0.28,
      width: 0.005,
      speed: 0.42,
      color: Color(0xFF571FB8),
      intensity: 1.0,
    ),
    _RibbonSpec(
      offset: Offset(-0.12, -0.05),
      phase: 5.8,
      amplitude: 0.34,
      width: 0.0015,
      speed: 0.32,
      color: Color(0xFF2EF2B3),
      intensity: 0.8,
    ),
  ];

  static const Map<AuroraTone, List<double>> _tones = <AuroraTone, List<double>>{
    AuroraTone.home: <double>[1.0, 1.0, 1.0],
    AuroraTone.sources: <double>[0.8, 1.25, 0.55],
    AuroraTone.services: <double>[1.15, 0.9, 0.9],
    AuroraTone.safety: <double>[0.62, 1.15, 1.3],
  };

  @override
  void paint(Canvas canvas, Size size) {
    final time = seconds.value;
    final t = time * 0.18; // the shader slows time down like this
    final rect = Offset.zero & size;
    final aspect = size.height == 0 ? 1.0 : size.width / size.height;

    canvas.drawRect(rect, Paint()..color = const Color(0xFF01050E));

    final multipliers = _tones[tone] ?? const <double>[1, 1, 1];

    // Soft blooms first, then the bright cores, so the ribbons glow.
    for (var i = 0; i < _ribbons.length; i++) {
      final spec = _ribbons[i];
      final path = _ribbonPath(size, aspect, spec, t);
      if (path == null) continue;
      final intensity = i < 3 ? multipliers[i] : 1.0;
      final color = spec.color.withOpacity((0.20 * spec.intensity * intensity).clamp(0.0, 1.0).toDouble());
      canvas.drawPath(
        path,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeCap = StrokeCap.round
          ..strokeWidth = size.shortestSide * (spec.width * 6.5 + 0.02)
          ..color = color
          ..maskFilter = MaskFilter.blur(BlurStyle.normal, size.shortestSide * 0.05),
      );
    }

    for (var i = 0; i < _ribbons.length; i++) {
      final spec = _ribbons[i];
      final path = _ribbonPath(size, aspect, spec, t);
      if (path == null) continue;
      final intensity = i < 3 ? multipliers[i] : 1.0;
      canvas.drawPath(
        path,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeCap = StrokeCap.round
          ..strokeWidth = math.max(1.2, size.shortestSide * spec.width * 2.2)
          ..color = spec.color.withOpacity((0.85 * spec.intensity * intensity).clamp(0.0, 1.0).toDouble())
          ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 2.2),
      );
    }

    _paintParticles(canvas, size, time);
    _paintVignette(canvas, size);
  }

  Path? _ribbonPath(Size size, double aspect, _RibbonSpec spec, double t) {
    const samples = 30;
    final path = Path();
    var started = false;
    for (var i = 0; i <= samples; i++) {
      final u = i / samples;
      // Shader space: x and y are centred and aspect-corrected.
      final px = (u - 0.5) * aspect + spec.offset.dx;
      final wave = math.sin(px * 2.4 + t * spec.speed * 4 + spec.phase) * spec.amplitude +
          math.sin(px * 5.3 - t * spec.speed * 2.1 + spec.phase * 1.7) * spec.amplitude * 0.28;
      final py = wave +
          math.sin(px * 0.9 + spec.phase) * 0.05 -
          spec.offset.dy;
      final point = Offset(u * size.width, (0.5 - py * 0.5) * size.height);
      if (!started) {
        path.moveTo(point.dx, point.dy);
        started = true;
      } else {
        path.lineTo(point.dx, point.dy);
      }
    }
    return started ? path : null;
  }

  void _paintParticles(Canvas canvas, Size size, double time) {
    final random = math.Random(7);
    final paint = Paint();
    for (var i = 0; i < 64; i++) {
      final baseX = random.nextDouble();
      final baseY = random.nextDouble();
      final twinkle = random.nextDouble() * math.pi * 2;
      final drift = time * 0.004;
      final x = ((baseX + drift) % 1.0) * size.width;
      final y = baseY * size.height;
      final alpha = (0.25 + 0.35 * (0.5 + 0.5 * math.sin(time * 1.6 + twinkle)));
      paint.color = const Color(0xFF73E6FF).withOpacity(alpha.clamp(0.0, 0.7).toDouble());
      canvas.drawCircle(Offset(x, y), i % 3 == 0 ? 1.3 : 0.8, paint);
    }
  }

  void _paintVignette(Canvas canvas, Size size) {
    final rect = Offset.zero & size;
    final paint = Paint()
      ..shader = RadialGradient(
        radius: 0.78,
        colors: <Color>[Colors.transparent, const Color(0xCC01050E)],
        stops: const <double>[0.45, 1.0],
      ).createShader(rect);
    canvas.drawRect(rect, paint);
  }

  @override
  bool shouldRepaint(covariant _AuroraPainter oldDelegate) => oldDelegate.tone != tone;
}
