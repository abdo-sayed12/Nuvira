import 'package:flutter/material.dart';
import '../theme/app_theme.dart';
import '../theme/app_localization.dart';

class MedicalServicesView extends StatelessWidget {
  const MedicalServicesView({super.key});

  @override
  Widget build(BuildContext context) {
    final isAr = AppLocalization.isArabic(context);
    final isMobile = AppTheme.isMobile(context);
    final hPad = AppTheme.screenPadding(context);
    final topPad = isMobile ? 72.0 : 100.0;

    return SingleChildScrollView(
      padding: EdgeInsets.only(top: topPad, bottom: 40, left: hPad, right: hPad),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 720),
          child: Container(
            padding: const EdgeInsets.all(24),
            decoration: BoxDecoration(
              color: AppTheme.cardBg.withOpacity(0.8),
              borderRadius: BorderRadius.circular(24),
              border: Border.all(color: Colors.white.withOpacity(0.1)),
            ),
            child: Column(
              children: [
                Icon(Icons.schedule_rounded, color: AppTheme.turquoise, size: 42),
                const SizedBox(height: 14),
                Text(
                  isAr ? 'الخدمات الصحية الشريكة (قريباً)' : 'Partner Health Services (Coming Soon)',
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 12),
                Text(
                  isAr
                      ? 'نعمل على اتفاقيات رسمية مع معامل التحاليل ومراكز الأشعة، وسنعلن عنها هنا عند اكتمال الترخيص والتعاقد.'
                      : 'We are working on official agreements with medical analysis laboratories and scan centers, and we will announce them here once licensing and contracts are finalized.',
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: Colors.white70, fontSize: 14, height: 1.6),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
