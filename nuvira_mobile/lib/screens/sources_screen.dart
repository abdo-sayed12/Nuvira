import 'package:flutter/material.dart';
import '../theme/app_theme.dart';

class SourcesScreen extends StatelessWidget {
  const SourcesScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Information Sources')),
      body: Stack(
        children: [
          CustomPaint(painter: GlassPainter(), child: Container()),
          const Center(
            child: Padding(
              padding: EdgeInsets.all(24),
              child: Text(
                'Independent External Health Information Sources\n(WHO, MedlinePlus, Mayo Clinic, NHS, Saudi MOH, MSD Manual, SFDA)',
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
