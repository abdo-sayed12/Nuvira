import 'package:flutter/material.dart';
import '../theme/app_theme.dart';

class ServicesScreen extends StatelessWidget {
  const ServicesScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Partner Health Services')),
      body: Stack(
        children: [
          CustomPaint(painter: GlassPainter(), child: Container()),
          const Center(
            child: Padding(
              padding: EdgeInsets.all(24),
              child: Text(
                'Partner Health Services are coming soon after official licensing and agreements.',
                textAlign: TextAlign.center,
                style: TextStyle(color: Colors.white, fontSize: 16),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
