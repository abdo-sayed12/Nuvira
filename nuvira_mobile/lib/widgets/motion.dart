import 'dart:ui' as ui;
import 'package:flutter/material.dart';

/// The easing the website uses for its entrances (`premiumEase` in
/// frontend/src/components/WarpText.tsx): fast out of the gate, long soft
/// landing.
const Curve kPremiumEase = Cubic(0.22, 1, 0.36, 1);

/// Same numbers as the site's transitions.
const Duration kPageTransition = Duration(milliseconds: 420);
const Duration kElementEntrance = Duration(milliseconds: 620);

/// Fade + lift + slight scale + a short blur, once, when the widget first
/// appears. This is the framer-motion entrance the site uses on headings,
/// cards and messages.
class EntranceIn extends StatefulWidget {
  final Widget child;
  final Duration delay;
  final Duration duration;
  final Offset offset;
  final double scaleFrom;
  final bool blur;

  const EntranceIn({
    super.key,
    required this.child,
    this.delay = Duration.zero,
    this.duration = kElementEntrance,
    this.offset = const Offset(0, 18),
    this.scaleFrom = 0.985,
    this.blur = true,
  });

  @override
  State<EntranceIn> createState() => _EntranceInState();
}

class _EntranceInState extends State<EntranceIn> with SingleTickerProviderStateMixin {
  late final AnimationController _controller =
      AnimationController(vsync: this, duration: widget.duration);
  late final Animation<double> _curved =
      CurvedAnimation(parent: _controller, curve: kPremiumEase);

  @override
  void initState() {
    super.initState();
    if (widget.delay == Duration.zero) {
      _controller.forward();
    } else {
      Future<void>.delayed(widget.delay, () {
        if (mounted) _controller.forward();
      });
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _curved,
      child: widget.child,
      builder: (context, child) {
        final t = _curved.value;
        Widget result = Opacity(
          opacity: t.clamp(0.0, 1.0).toDouble(),
          child: Transform.translate(
            offset: Offset(
              widget.offset.dx * (1 - t),
              widget.offset.dy * (1 - t),
            ),
            child: Transform.scale(
              scale: widget.scaleFrom + (1 - widget.scaleFrom) * t,
              child: child,
            ),
          ),
        );
        final sigma = widget.blur ? (1 - t) * 6 : 0.0;
        if (sigma > 0.4) {
          result = ImageFiltered(
            imageFilter: ui.ImageFilter.blur(sigmaX: sigma, sigmaY: sigma),
            child: result,
          );
        }
        return result;
      },
    );
  }
}

/// Cross-fades between pages with the site's page transition: the incoming
/// page rises 2% and settles while the outgoing one fades away.
class PageMotionSwitcher extends StatelessWidget {
  final Object pageKey;
  final Widget child;

  const PageMotionSwitcher({
    super.key,
    required this.pageKey,
    required this.child,
  });

  @override
  Widget build(BuildContext context) {
    return AnimatedSwitcher(
      duration: kPageTransition,
      switchInCurve: kPremiumEase,
      switchOutCurve: Curves.easeInCubic,
      layoutBuilder: (currentChild, previousChildren) => Stack(
        fit: StackFit.expand,
        children: <Widget>[
          ...previousChildren,
          if (currentChild != null) currentChild,
        ],
      ),
      transitionBuilder: (child, animation) {
        return FadeTransition(
          opacity: animation,
          child: SlideTransition(
            position: Tween<Offset>(
              begin: const Offset(0, 0.022),
              end: Offset.zero,
            ).animate(animation),
            child: ScaleTransition(
              scale: Tween<double>(begin: 0.992, end: 1).animate(animation),
              child: child,
            ),
          ),
        );
      },
      child: KeyedSubtree(key: ValueKey<Object>(pageKey), child: child),
    );
  }
}

/// The three pulsing dots the chat uses while an answer is on its way.
class TypingDots extends StatefulWidget {
  final Color color;
  final double size;

  const TypingDots({super.key, this.color = const Color(0xFF00D4B2), this.size = 7});

  @override
  State<TypingDots> createState() => _TypingDotsState();
}

class _TypingDotsState extends State<TypingDots> with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1200),
  )..repeat();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, _) {
        return Row(
          mainAxisSize: MainAxisSize.min,
          children: List<Widget>.generate(3, (i) {
            final phase = (_controller.value - i * 0.18) % 1.0;
            final wave = (1 - (phase * 2 - 1).abs()).clamp(0.0, 1.0).toDouble();
            return Padding(
              padding: EdgeInsets.only(right: i == 2 ? 0 : widget.size * 0.75),
              child: Transform.translate(
                offset: Offset(0, -3.2 * wave),
                child: Container(
                  width: widget.size,
                  height: widget.size,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: widget.color.withOpacity(0.35 + 0.65 * wave),
                  ),
                ),
              ),
            );
          }),
        );
      },
    );
  }
}
