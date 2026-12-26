import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/scheduler.dart';
import 'package:flutter/services.dart';

/// A port of the website's LiquidButton (frontend/src/components/LiquidButton.tsx).
///
/// The fill is a blob that grows from wherever the finger lands, springs toward
/// the far corner with the site's spring (150 / 24), stretches along the
/// direction of travel, keeps a slow liquid wobble, and throws a ripple ring on
/// tap. The label flips to the active colour exactly where the blob covers it.
enum LiquidVariant { primary, secondary, nav, navActive, ghost, emergency }

class LiquidButton extends StatefulWidget {
  final Widget child;
  final VoidCallback? onPressed;
  final LiquidVariant variant;
  final EdgeInsets padding;
  final double minHeight;
  final double borderRadius;

  const LiquidButton({
    super.key,
    required this.child,
    this.onPressed,
    this.variant = LiquidVariant.primary,
    this.padding = const EdgeInsets.symmetric(horizontal: 22, vertical: 13),
    this.minHeight = 48,
    this.borderRadius = 999,
  });

  @override
  State<LiquidButton> createState() => _LiquidButtonState();
}

class _LiquidStyle {
  final Color fill;
  final Color text;
  final Color activeText;
  final Color border;
  final Color? background;
  final Gradient? gradient;
  final List<BoxShadow>? shadow;

  const _LiquidStyle({
    required this.fill,
    required this.text,
    required this.activeText,
    required this.border,
    this.background,
    this.gradient,
    this.shadow,
  });

  static _LiquidStyle of(LiquidVariant variant) {
    switch (variant) {
      case LiquidVariant.primary:
        return _LiquidStyle(
          fill: const Color(0xFF2DD4BF),
          text: Colors.white,
          activeText: const Color(0xFF042F2E),
          border: const Color(0xFF2DD4BF).withOpacity(0.65),
          gradient: const LinearGradient(
            colors: <Color>[Color(0xF205967A), Color(0xF2059685)],
            begin: Alignment.centerLeft,
            end: Alignment.centerRight,
          ),
          shadow: <BoxShadow>[
            BoxShadow(
              color: const Color(0xFF134E4A).withOpacity(0.45),
              blurRadius: 18,
              offset: const Offset(0, 8),
            ),
          ],
        );
      case LiquidVariant.secondary:
        return _LiquidStyle(
          fill: const Color(0xFF5EEAD4),
          text: const Color(0xFFE2E8F0),
          activeText: const Color(0xFF042F2E),
          border: const Color(0xFF5EEAD4).withOpacity(0.34),
          background: const Color(0x80101E33),
        );
      case LiquidVariant.nav:
        return _LiquidStyle(
          fill: const Color(0xFF22D3EE).withOpacity(0.22),
          text: const Color(0xFFCBD5E1),
          activeText: Colors.white,
          border: Colors.transparent,
        );
      case LiquidVariant.navActive:
        return _LiquidStyle(
          fill: const Color(0xFF14B8A6).withOpacity(0.34),
          text: Colors.white,
          activeText: Colors.white,
          border: const Color(0xFF67E8F9).withOpacity(0.35),
          gradient: const LinearGradient(
            colors: <Color>[Color(0x4014B8A6), Color(0x3316A3E3), Color(0x4034D399)],
            begin: Alignment.centerLeft,
            end: Alignment.centerRight,
          ),
        );
      case LiquidVariant.ghost:
        return _LiquidStyle(
          fill: const Color(0xFF22D3EE).withOpacity(0.18),
          text: const Color(0xFFCBD5E1),
          activeText: Colors.white,
          border: Colors.white.withOpacity(0.12),
          background: Colors.white.withOpacity(0.05),
        );
      case LiquidVariant.emergency:
        return _LiquidStyle(
          fill: Colors.white,
          text: Colors.white,
          activeText: const Color(0xFFDC2626),
          border: const Color(0xFFF87171).withOpacity(0.45),
          background: const Color(0xF2EF4444),
          shadow: <BoxShadow>[
            BoxShadow(
              color: const Color(0xFFEF4444).withOpacity(0.45),
              blurRadius: 26,
              offset: const Offset(0, 10),
            ),
          ],
        );
    }
  }
}

class _RingState {
  final double radius;
  final double opacity;
  final double stroke;

  const _RingState({required this.radius, required this.opacity, required this.stroke});
}

class _LiquidButtonState extends State<LiquidButton> with SingleTickerProviderStateMixin {
  late final Ticker _ticker = createTicker(_tick);
  final math.Random _random = math.Random();
  final GlobalKey _boxKey = GlobalKey();

  Size _size = Size.zero;
  Offset _origin = Offset.zero;
  double _radius = 0;
  double _radiusVelocity = 0;
  double _stretch = 1;
  double _angle = 0;
  double _speed = 0;
  double _time = 0;
  bool _pointerActive = false;
  bool _pressed = false;

  int _ringPhase = 0;
  double _ringProgress = 0;
  Offset _ringPos = Offset.zero;
  double _ringEscapeAngle = -math.pi / 2;
  double _ringPeakScale = 0.58;
  double _ringDipRatio = 0.86;
  double _ringSpeedMult = 1;

  int _lastMicros = 0;
  Offset? _lastPointer;
  int _lastPointerMicros = 0;

  @override
  void dispose() {
    _ticker.dispose();
    super.dispose();
  }

  void _ensureTicking() {
    if (!_ticker.isActive) {
      _lastMicros = 0;
      _ticker.start();
    }
  }

  void _tick(Duration elapsed) {
    final micros = elapsed.inMicroseconds;
    final dt = _lastMicros == 0
        ? 1 / 60
        : ((micros - _lastMicros) / 1000000).clamp(1 / 240, 1 / 30).toDouble();
    _lastMicros = micros;
    _time += dt;

    // The keyboard opening or a rotation changes the button's box while the
    // blob is grown; re-measure so the fill still reaches every corner and the
    // spring settles on the real size.
    if (_pointerActive) {
      final measured = _measure();
      if (measured.width > 0 && measured.height > 0 && measured != _size) {
        _size = measured;
      }
    }

    final desiredStretch = 1 + _speed * 0.55;
    _stretch += (desiredStretch - _stretch) * (1 - math.exp(-dt / 0.08));
    _speed += (0 - _speed) * (1 - math.exp(-dt / 0.105));

    final targetRadius =
        _pointerActive ? _maxCornerDistance() * math.sqrt(_stretch) * 1.14 : 0.0;
    const spring = 150.0;
    const damping = 24.0;
    final acceleration = (targetRadius - _radius) * spring - _radiusVelocity * damping;
    _radiusVelocity += acceleration * dt;
    _radius += _radiusVelocity * dt;
    if (_radius < 0) {
      _radius = 0;
      _radiusVelocity = 0;
    }

    if (_ringPhase == 1) {
      _ringProgress += dt * 3.8 * _ringSpeedMult;
      if (_ringProgress >= 1) {
        _ringPhase = 2;
        _ringProgress = 0;
      }
    } else if (_ringPhase == 2) {
      _ringProgress += dt * 7.8 * _ringSpeedMult;
      if (_ringProgress >= 1) {
        _ringPhase = 3;
        _ringProgress = 0;
      }
    } else if (_ringPhase == 3) {
      _ringProgress += dt * 3.5 * _ringSpeedMult;
      final glide = math.max(_size.width, _size.height) * 1.55 * dt * _ringSpeedMult;
      _ringPos += Offset(math.cos(_ringEscapeAngle), math.sin(_ringEscapeAngle)) * glide;
      if (_ringProgress >= 1) {
        _ringPhase = 0;
        _ringProgress = 0;
      }
    }

    setState(() {});

    if (!_pointerActive && _radius < 0.4 && _ringPhase == 0) {
      _ticker.stop();
      _lastMicros = 0;
    }
  }

  double _maxCornerDistance() {
    if (_size.isEmpty) return 0;
    final x = _origin.dx;
    final y = _origin.dy;
    final w = _size.width;
    final h = _size.height;
    final distances = <double>[
      math.sqrt(x * x + y * y),
      math.sqrt((w - x) * (w - x) + y * y),
      math.sqrt(x * x + (h - y) * (h - y)),
      math.sqrt((w - x) * (w - x) + (h - y) * (h - y)),
    ];
    return distances.reduce(math.max);
  }

  void _updatePointer(Offset local) {
    final now = DateTime.now().microsecondsSinceEpoch;
    if (_lastPointer != null && _lastPointerMicros > 0) {
      final elapsedMs = math.max(8.0, (now - _lastPointerMicros) / 1000);
      final delta = local - _lastPointer!;
      _speed = (delta.distance / elapsedMs / 1.65).clamp(0.0, 1.0).toDouble();
      if (delta.distance > 0.5) {
        _angle = math.atan2(delta.dy, delta.dx);
      }
    }
    _lastPointer = local;
    _lastPointerMicros = now;
    setState(() {
      _origin = local;
      _pointerActive = true;
    });
    _ensureTicking();
  }

  void _release() {
    if (!mounted) return;
    _lastPointerMicros = 0;
    setState(() {
      _pointerActive = false;
      _pressed = false;
    });
    _ensureTicking();
  }

  Size _measure() {
    final box = _boxKey.currentContext?.findRenderObject();
    if (box is RenderBox && box.hasSize) return box.size;
    return _size;
  }

  void _tapImpulse(Offset local) {
    final size = _measure();
    final center = Offset(size.width / 2, size.height / 2);
    final delta = local - center;
    final baseAngle = delta.distance > 2 ? math.atan2(delta.dy, delta.dx) : -math.pi / 2;
    setState(() {
      _size = size;
      _origin = local;
      _pointerActive = true;
      _ringPos = local;
      _ringPhase = 1;
      _ringProgress = 0;
      _ringPeakScale = 0.56 + _random.nextDouble() * 0.09;
      _ringDipRatio = 0.82 + _random.nextDouble() * 0.08;
      _ringSpeedMult = 0.92 + _random.nextDouble() * 0.22;
      _ringEscapeAngle = baseAngle + (_random.nextDouble() - 0.5) * 0.85;
      _radiusVelocity += 130 + _random.nextDouble() * 50;
      _pressed = true;
    });
    HapticFeedback.lightImpact();
    _ensureTicking();
  }

  Path _blobPath() {
    final path = Path();
    if (_radius <= 0.5 || _size.isEmpty) return path;
    final axisScale = math.sqrt(_stretch);
    final rx = _radius * axisScale;
    final ry = _radius / axisScale;
    const steps = 44;
    for (var i = 0; i <= steps; i++) {
      final theta = (i / steps) * 2 * math.pi;
      final wobble = 1 +
          0.055 * math.sin(3 * theta + _time * 2.1) +
          0.035 * math.sin(5 * theta - _time * 1.7);
      final px = math.cos(theta) * rx * wobble;
      final py = math.sin(theta) * ry * wobble;
      final rotated = Offset(
        px * math.cos(_angle) - py * math.sin(_angle),
        px * math.sin(_angle) + py * math.cos(_angle),
      );
      final point = _origin + rotated;
      if (i == 0) {
        path.moveTo(point.dx, point.dy);
      } else {
        path.lineTo(point.dx, point.dy);
      }
    }
    path.close();
    return path;
  }

  _RingState _ringState() {
    if (_ringPhase == 0 || _size.isEmpty) {
      return const _RingState(radius: 0, opacity: 0, stroke: 0);
    }
    final base = math.min(_size.width, _size.height);
    final peak = base * _ringPeakScale;
    final dip = peak * _ringDipRatio;
    double radius;
    double opacity;
    double stroke;
    if (_ringPhase == 1) {
      final easeOut = 1 - math.pow(1 - _ringProgress, 3).toDouble();
      radius = easeOut * peak;
      opacity = 0.95 - _ringProgress * 0.12;
      stroke = 2.6 - _ringProgress * 0.3;
    } else if (_ringPhase == 2) {
      final recoil = math.sin(_ringProgress * math.pi);
      radius = peak - recoil * (peak - dip);
      opacity = 0.88;
      stroke = 2.3;
    } else {
      final p = _ringProgress;
      radius = dip + p * math.max(_size.width, _size.height) * 0.85;
      opacity = math.max(0.0, 0.88 * (1 - p));
      stroke = math.max(1.0, 2.3 * (1 - p * 0.6));
    }
    return _RingState(
      radius: math.max(0.0, radius),
      opacity: opacity.clamp(0.0, 1.0).toDouble(),
      stroke: stroke,
    );
  }

  Widget _label(_LiquidStyle style, Color color) {
    return Padding(
      padding: widget.padding,
      child: DefaultTextStyle.merge(
        style: TextStyle(color: color, fontWeight: FontWeight.w700, fontSize: 15),
        child: IconTheme.merge(
          data: IconThemeData(color: color, size: 18),
          child: widget.child,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final style = _LiquidStyle.of(widget.variant);
    final enabled = widget.onPressed != null;
    final blob = _blobPath();
    final ring = _ringState();

    return Listener(
          onPointerDown: enabled ? (e) => _tapImpulse(e.localPosition) : null,
          onPointerMove: enabled ? (e) => _updatePointer(e.localPosition) : null,
          onPointerUp: enabled ? (_) => _release() : null,
          onPointerCancel: enabled ? (_) => _release() : null,
          child: GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: enabled
                ? () {
                    final callback = widget.onPressed!;
                    callback();
                    // On a phone there is no hover to keep the fill grown: let it
                    // settle once the tap has gone through, so a keyboard opening
                    // over the button cannot leave the blob frozen open.
                    _release();
                  }
                : null,
            child: AnimatedScale(
              scale: _pressed ? 0.96 : 1,
              duration: const Duration(milliseconds: 90),
              curve: Curves.easeOut,
              child: Opacity(
                opacity: enabled ? 1 : 0.5,
                child: Container(
                  key: _boxKey,
                  constraints: BoxConstraints(minHeight: widget.minHeight),
                  decoration: BoxDecoration(
                    color: style.gradient == null ? style.background : null,
                    gradient: style.gradient,
                    borderRadius: BorderRadius.circular(widget.borderRadius),
                    border: Border.all(color: style.border, width: 1.4),
                    boxShadow: style.shadow,
                  ),
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(widget.borderRadius),
                    child: Stack(
                      alignment: Alignment.center,
                      children: <Widget>[
                        Positioned.fill(
                          child: CustomPaint(
                            painter: _LiquidPainter(
                              blob: blob,
                              fill: style.fill,
                              ring: ring,
                              ringCenter: _ringPos,
                              ringColor: style.activeText,
                              wobble: _time,
                            ),
                          ),
                        ),
                        _label(style, style.text),
                        ClipPath(
                          clipper: _BlobClipper(blob),
                          child: _label(style, style.activeText),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
        );
  }
}

class _BlobClipper extends CustomClipper<Path> {
  final Path blob;

  const _BlobClipper(this.blob);

  @override
  Path getClip(Size size) => blob;

  @override
  bool shouldReclip(covariant _BlobClipper oldClipper) => true;
}

class _LiquidPainter extends CustomPainter {
  final Path blob;
  final Color fill;
  final _RingState ring;
  final Offset ringCenter;
  final Color ringColor;
  final double wobble;

  _LiquidPainter({
    required this.blob,
    required this.fill,
    required this.ring,
    required this.ringCenter,
    required this.ringColor,
    required this.wobble,
  });

  @override
  void paint(Canvas canvas, Size size) {
    if (!blob.getBounds().isEmpty) {
      canvas.drawPath(
        blob,
        Paint()
          ..color = fill
          ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 1.6),
      );
    }
    if (ring.opacity > 0.01 && ring.radius > 0.5) {
      final path = Path();
      const steps = 40;
      for (var i = 0; i <= steps; i++) {
        final theta = (i / steps) * 2 * math.pi;
        final wobbleEdge = 1 + 0.03 * math.sin(4 * theta + wobble * 3.4);
        final point =
            ringCenter + Offset(math.cos(theta), math.sin(theta)) * (ring.radius * wobbleEdge);
        if (i == 0) {
          path.moveTo(point.dx, point.dy);
        } else {
          path.lineTo(point.dx, point.dy);
        }
      }
      path.close();
      canvas.drawPath(
        path,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = ring.stroke
          ..color = ringColor.withOpacity(ring.opacity),
      );
    }
  }

  @override
  bool shouldRepaint(covariant _LiquidPainter oldDelegate) => true;
}
