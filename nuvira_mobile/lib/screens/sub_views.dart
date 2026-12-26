import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import '../theme/app_localization.dart';
import '../theme/app_theme.dart';
import '../widgets/emergency_modal.dart';

class WebEmergencyFooter extends StatelessWidget {
  final String lang;
  const WebEmergencyFooter({super.key, required this.lang});

  @override
  Widget build(BuildContext context) {
    final t = (String k) => AppLocalization.tr(lang, k);
    final isAr = lang.toLowerCase() == 'ar';
    return Container(
      margin: const EdgeInsets.only(top: 28),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFF040811).withOpacity(0.95),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: Colors.white.withOpacity(0.07)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              ElevatedButton.icon(
                style: ElevatedButton.styleFrom(
                  backgroundColor: AppTheme.dangerRed,
                  foregroundColor: Colors.white,
                  elevation: 8,
                  shadowColor: AppTheme.dangerRed.withOpacity(0.5),
                  padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                ),
                onPressed: () => EmergencyModal.show(context, lang),
                icon: const Icon(Icons.warning_amber_rounded, size: 19),
                label: Text(
                  t('emergency'),
                  style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 14),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  t('tagline'),
                  style: const TextStyle(color: Colors.white54, fontSize: 12),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Text(
            isAr
                ? 'خدمة معلومات صحية عامة فقط — ليست تشخيصاً ولا علاجاً. في الطوارئ اتصل بالخدمات المحلية فوراً.'
                : 'General health information only — not a diagnosis or treatment. For emergencies, contact local services immediately.',
            style: const TextStyle(
              color: AppTheme.turquoise,
              fontSize: 12,
              fontWeight: FontWeight.w600,
            ),
          ),
        ],
      ),
    );
  }
}

class HomeView extends StatelessWidget {
  final String lang;
  final VoidCallback onStartChat;
  final VoidCallback onExploreServices;

  const HomeView({
    super.key,
    required this.lang,
    required this.onStartChat,
    required this.onExploreServices,
  });

  @override
  Widget build(BuildContext context) {
    final t = (String k) => AppLocalization.tr(lang, k);
    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(18, 22, 18, 32),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            t('hero_badge').replaceAll('✨ ', '').toUpperCase(),
            style: const TextStyle(
              color: AppTheme.turquoise,
              fontSize: 12,
              fontWeight: FontWeight.w800,
              letterSpacing: 1.4,
            ),
          ),
          const SizedBox(height: 12),
          ShaderMask(
            shaderCallback: (bounds) => const LinearGradient(
              colors: [Color(0xFF34D399), Color(0xFF10B981), Color(0xFF00D4B2)],
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
            ).createShader(bounds),
            child: Text(
              t('hero_title'),
              style: Theme.of(context).textTheme.headlineLarge?.copyWith(
                    color: Colors.white,
                    fontSize: 32,
                    fontWeight: FontWeight.w900,
                    height: 1.18,
                  ),
            ),
          ),
          const SizedBox(height: 14),
          Text(
            t('hero_desc'),
            style: const TextStyle(color: AppTheme.mutedText, fontSize: 14.5, height: 1.6),
          ),
          const SizedBox(height: 24),
          Wrap(
            spacing: 12,
            runSpacing: 12,
            children: [
              Container(
                decoration: BoxDecoration(
                  gradient: AppTheme.emeraldButtonGradient,
                  borderRadius: BorderRadius.circular(30),
                  boxShadow: [
                    BoxShadow(
                      color: AppTheme.emerald.withOpacity(0.4),
                      blurRadius: 18,
                      offset: const Offset(0, 6),
                    ),
                  ],
                ),
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: Colors.transparent,
                    shadowColor: Colors.transparent,
                    foregroundColor: Colors.white,
                    padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 14),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(30)),
                  ),
                  onPressed: onStartChat,
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(t('start_chat_btn'), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 14.5)),
                      const SizedBox(width: 8),
                      const Icon(Icons.arrow_forward_rounded, size: 18),
                    ],
                  ),
                ),
              ),
              OutlinedButton(
                style: OutlinedButton.styleFrom(
                  foregroundColor: Colors.white,
                  backgroundColor: Colors.white.withOpacity(0.03),
                  side: BorderSide(color: Colors.white.withOpacity(0.16)),
                  padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 14),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(30)),
                ),
                onPressed: onExploreServices,
                child: Text(
                  t('explore_services_btn'),
                  style: const TextStyle(color: Colors.white70, fontWeight: FontWeight.w700, fontSize: 14),
                ),
              ),
            ],
          ),
          const SizedBox(height: 28),
          // بطاقة CARE SIGNAL المطابقة لموقع الويب
          Container(
            width: double.infinity,
            padding: const EdgeInsets.all(22),
            decoration: BoxDecoration(
              gradient: AppTheme.webCardGradient,
              borderRadius: BorderRadius.circular(26),
              border: Border.all(color: Colors.white.withOpacity(0.09)),
              boxShadow: [
                BoxShadow(
                  color: Colors.black.withOpacity(0.45),
                  blurRadius: 24,
                  offset: const Offset(0, 12),
                ),
              ],
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Icon(Icons.verified_user_rounded, color: AppTheme.turquoise, size: 20),
                    const SizedBox(width: 8),
                    Text(
                      t('care_signal').toUpperCase(),
                      style: const TextStyle(
                        color: AppTheme.turquoise,
                        fontWeight: FontWeight.w800,
                        fontSize: 12.5,
                        letterSpacing: 1.1,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Text(
                  t('care_title'),
                  style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w900, height: 1.25),
                ),
                const SizedBox(height: 18),
                _webInnerSignalCard(
                  Icons.description_outlined,
                  t('grounded_title'),
                  t('grounded_desc'),
                ),
                const SizedBox(height: 12),
                _webInnerSignalCard(
                  Icons.health_and_safety_outlined,
                  t('emerg_aware_title'),
                  t('emerg_aware_desc'),
                ),
              ],
            ),
          ),
          WebEmergencyFooter(lang: lang),
        ],
      ),
    );
  }

  Widget _webInnerSignalCard(IconData icon, String title, String subtitle) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFF111D30).withOpacity(0.85),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: Colors.white.withOpacity(0.06)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 44,
            height: 44,
            decoration: BoxDecoration(
              color: const Color(0xFF0A2E2A),
              borderRadius: BorderRadius.circular(13),
              border: Border.all(color: AppTheme.turquoise.withOpacity(0.25)),
            ),
            child: Icon(icon, color: AppTheme.turquoise, size: 22),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 15.5)),
                const SizedBox(height: 5),
                Text(subtitle, style: const TextStyle(color: AppTheme.mutedText, fontSize: 13, height: 1.45)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class SourcesView extends StatelessWidget {
  final String lang;
  const SourcesView({super.key, required this.lang});

  static const List<Map<String, String>> _sources = [
    {'rank': '#1', 'name': 'World Health Organization (WHO)', 'arName': 'منظمة الصحة العالمية (WHO)', 'desc': 'Public health fact sheets and reference publications. Independent external source only — Nuvira is not affiliated with or endorsed by WHO.', 'arDesc': 'صحائف الوقائع والمنشورات الصحية العامة. مصدر خارجي مستقل فقط دون أي تبعية أو اعتماد.', 'url': 'https://www.who.int/health-topics'},
    {'rank': '#2', 'name': 'MedlinePlus (U.S. NLM)', 'arName': 'ميدلاين بلس (MedlinePlus)', 'desc': 'Plain-language public health information from the U.S. National Library of Medicine. Independent external source.', 'arDesc': 'معلومات صحية عامة بلغة مبسطة من المكتبة الوطنية الأمريكية للطب. مصدر خارجي مستقل.', 'url': 'https://medlineplus.gov/healthtopics.html'},
    {'rank': '#3', 'name': 'Mayo Clinic', 'arName': 'مايو كلينك (Mayo Clinic)', 'desc': 'General health overview pages on symptoms and conditions from Mayo Clinic. Independent external source only.', 'arDesc': 'صفحات معلومات صحية عامة حول الأعراض والحالات من مايو كلينك. مصدر خارجي مستقل.', 'url': 'https://www.mayoclinic.org/diseases-conditions'},
    {'rank': '#4', 'name': 'NHS (UK)', 'arName': 'هيئة الصحة البريطانية (NHS)', 'desc': 'Public health condition overviews and guidance on when to seek medical advice. Independent external source.', 'arDesc': 'نظرة عامة على الحالات الصحية ومتى تطلب المشورة الطبية. مصدر خارجي مستقل.', 'url': 'https://www.nhs.uk/conditions/'},
    {'rank': '#5', 'name': 'Saudi Ministry of Health', 'arName': 'وزارة الصحة السعودية', 'desc': 'Arabic public awareness pages on chronic and common health topics. Independent external source.', 'arDesc': 'صفحات توعية صحية عامة بالعربية عن الحالات المزمنة والشائعة. مصدر خارجي مستقل.', 'url': 'https://www.moh.gov.sa/awarenessplateform/Pages/default.aspx'},
    {'rank': '#6', 'name': 'MSD Manual (Arabic)', 'arName': 'دليل MSD الطبي (بالعربية)', 'desc': 'Arabic reference overviews of common symptoms and health conditions. Independent external source.', 'arDesc': 'النسخة العربية لنظرات عامة مرجعية حول الأعراض والحالات الصحية. مصدر خارجي مستقل.', 'url': 'https://www.msdmanuals.com/ar/home'},
    {'rank': '#7', 'name': 'Saudi Food & Drug Authority (SFDA)', 'arName': 'الهيئة العامة للغذاء والدواء', 'desc': 'Published medication safety notices and recalls. Independent external source.', 'arDesc': 'تنبيهات سلامة الأدوية والاستدعاءات المنشورة. مصدر خارجي مستقل.', 'url': 'https://www.sfda.gov.sa/ar'},
  ];

  @override
  Widget build(BuildContext context) {
    final t = (String k) => AppLocalization.tr(lang, k);
    final isAr = lang.toLowerCase() == 'ar';

    return ListView.builder(
      padding: const EdgeInsets.fromLTRB(18, 20, 18, 32),
      itemCount: _sources.length + 2,
      itemBuilder: (context, index) {
        // الهيدر المركزي الفخم المطابق لصورة الويب
        if (index == 0) {
          return Padding(
            padding: const EdgeInsets.only(bottom: 24),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.center,
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
                  decoration: BoxDecoration(
                    color: const Color(0xFF092626),
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(color: AppTheme.turquoise.withOpacity(0.35)),
                  ),
                  child: Text(
                    t('sources_badge'),
                    style: const TextStyle(
                      color: AppTheme.turquoise,
                      fontSize: 11.5,
                      fontWeight: FontWeight.w800,
                      letterSpacing: 1.1,
                    ),
                  ),
                ),
                const SizedBox(height: 14),
                Text(
                  t('sources_title'),
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    fontSize: 30,
                    fontWeight: FontWeight.w900,
                    color: Colors.white,
                    height: 1.18,
                  ),
                ),
                const SizedBox(height: 10),
                Text(
                  t('sources_desc'),
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    color: AppTheme.mutedText,
                    fontSize: 14,
                    height: 1.55,
                  ),
                ),
              ],
            ),
          );
        }

        if (index == _sources.length + 1) {
          return WebEmergencyFooter(lang: lang);
        }

        // كارت المصدر المطابق 100% لتصميم الويب الأصلي
        final s = _sources[index - 1];
        return Container(
          margin: const EdgeInsets.only(bottom: 16),
          decoration: BoxDecoration(
            gradient: AppTheme.webCardGradient,
            borderRadius: BorderRadius.circular(24),
            border: Border.all(color: Colors.white.withOpacity(0.08)),
            boxShadow: [
              BoxShadow(
                color: Colors.black.withOpacity(0.35),
                blurRadius: 18,
                offset: const Offset(0, 8),
              ),
            ],
          ),
          child: Material(
            color: Colors.transparent,
            child: InkWell(
              borderRadius: BorderRadius.circular(24),
              onTap: () async {
                final uri = Uri.parse(s['url']!);
                await launchUrl(uri, mode: LaunchMode.externalApplication);
              },
              child: Padding(
                padding: const EdgeInsets.all(22),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    // الصف العلوي: شارة الرقم #1 على اليسار وأيقونة الفتح على اليمين
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 7),
                          decoration: BoxDecoration(
                            color: const Color(0xFF072222),
                            borderRadius: BorderRadius.circular(20),
                            border: Border.all(color: AppTheme.turquoise.withOpacity(0.25)),
                          ),
                          child: Text(
                            s['rank']!,
                            style: const TextStyle(
                              color: AppTheme.turquoise,
                              fontWeight: FontWeight.w900,
                              fontSize: 13,
                            ),
                          ),
                        ),
                        const Icon(
                          Icons.open_in_new_rounded,
                          color: Colors.white38,
                          size: 19,
                        ),
                      ],
                    ),
                    const SizedBox(height: 18),
                    // اسم الجهة الطبية بخط عريض وبارز
                    Text(
                      isAr ? s['arName']! : s['name']!,
                      style: const TextStyle(
                        color: Colors.white,
                        fontWeight: FontWeight.w800,
                        fontSize: 20,
                        height: 1.25,
                      ),
                    ),
                    const SizedBox(height: 10),
                    // الوصف الطبي
                    Text(
                      isAr ? s['arDesc']! : s['desc']!,
                      style: const TextStyle(
                        color: AppTheme.mutedText,
                        fontSize: 13.5,
                        height: 1.55,
                      ),
                    ),
                    const SizedBox(height: 18),
                    // رابط VISIT OFFICIAL SITE → باللون الفيروزي
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          t('visit_site').replaceAll('↗', '').trim().toUpperCase(),
                          style: const TextStyle(
                            color: AppTheme.turquoise,
                            fontSize: 12,
                            fontWeight: FontWeight.w800,
                            letterSpacing: 1.1,
                          ),
                        ),
                        const SizedBox(width: 6),
                        const Icon(
                          Icons.arrow_forward_rounded,
                          color: AppTheme.turquoise,
                          size: 15,
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          ),
        );
      },
    );
  }
}

class SafetyView extends StatelessWidget {
  final String lang;
  const SafetyView({super.key, required this.lang});

  @override
  Widget build(BuildContext context) {
    final t = (String k) => AppLocalization.tr(lang, k);
    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(18, 20, 18, 32),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 6),
            decoration: BoxDecoration(
              color: const Color(0xFF092626),
              borderRadius: BorderRadius.circular(20),
              border: Border.all(color: AppTheme.turquoise.withOpacity(0.35)),
            ),
            child: Text(
              t('safety_badge'),
              style: const TextStyle(color: AppTheme.turquoise, fontSize: 11.5, fontWeight: FontWeight.w800),
            ),
          ),
          const SizedBox(height: 14),
          Text(
            t('safety_title'),
            style: const TextStyle(fontSize: 27, fontWeight: FontWeight.w900, height: 1.2),
          ),
          const SizedBox(height: 10),
          Text(
            t('safety_desc'),
            style: const TextStyle(color: AppTheme.mutedText, fontSize: 14, height: 1.55),
          ),
          const SizedBox(height: 22),
          // صندوق التحذير الطبي الطارئ المطابق للويب
          Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              gradient: LinearGradient(
                colors: [
                  const Color(0xFF2A0E17).withOpacity(0.92),
                  const Color(0xFF180910).withOpacity(0.95),
                ],
              ),
              borderRadius: BorderRadius.circular(22),
              border: Border.all(color: AppTheme.dangerRed.withOpacity(0.55)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Icon(Icons.warning_amber_rounded, color: AppTheme.dangerRed, size: 24),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        t('safety_emerg_box'),
                        style: const TextStyle(color: Colors.white, fontSize: 14, fontWeight: FontWeight.w700, height: 1.45),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                ElevatedButton.icon(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppTheme.dangerRed,
                    foregroundColor: Colors.white,
                    padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                  ),
                  onPressed: () => EmergencyModal.show(context, lang),
                  icon: const Icon(Icons.phone_in_talk, size: 18),
                  label: Text(t('call_emerg_now'), style: const TextStyle(fontWeight: FontWeight.w800)),
                ),
              ],
            ),
          ),
          const SizedBox(height: 18),
          _safetyCard(Icons.shield_outlined, t('not_doc_title'), t('not_doc_desc')),
          const SizedBox(height: 14),
          _safetyCard(Icons.menu_book_rounded, t('evidence_title'), t('evidence_desc')),
          const SizedBox(height: 14),
          _safetyCard(Icons.notification_important_outlined, t('escalation_title'), t('escalation_desc')),
          WebEmergencyFooter(lang: lang),
        ],
      ),
    );
  }

  Widget _safetyCard(IconData icon, String title, String desc) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        gradient: AppTheme.webCardGradient,
        borderRadius: BorderRadius.circular(22),
        border: Border.all(color: Colors.white.withOpacity(0.08)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 44,
            height: 44,
            decoration: BoxDecoration(
              color: const Color(0xFF092626),
              borderRadius: BorderRadius.circular(13),
              border: Border.all(color: AppTheme.turquoise.withOpacity(0.25)),
            ),
            child: Icon(icon, color: AppTheme.turquoise, size: 22),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16.5)),
                const SizedBox(height: 6),
                Text(desc, style: const TextStyle(color: AppTheme.mutedText, fontSize: 13.5, height: 1.5)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/*
 * Partner Health Services is intentionally locked behind servicesLive = false
 * until official contracts, licensing, and legal review are completed.
 */
class MedicalServicesView extends StatelessWidget {
  final String lang;
  const MedicalServicesView({super.key, required this.lang});

  static const bool servicesLive = false;

  @override
  Widget build(BuildContext context) {
    final isAr = lang.toLowerCase() == 'ar';
    return ListView(
      padding: const EdgeInsets.fromLTRB(18, 32, 18, 32),
      children: [
        Container(
          padding: const EdgeInsets.all(24),
          decoration: BoxDecoration(
            gradient: AppTheme.webCardGradient,
            borderRadius: BorderRadius.circular(24),
            border: Border.all(color: Colors.white.withOpacity(0.1)),
          ),
          child: Column(
            children: [
              Container(
                width: 60,
                height: 60,
                decoration: BoxDecoration(
                  color: const Color(0xFF092626),
                  borderRadius: BorderRadius.circular(18),
                  border: Border.all(color: AppTheme.turquoise.withOpacity(0.3)),
                ),
                child: const Icon(Icons.medical_services_outlined, color: AppTheme.turquoise, size: 30),
              ),
              const SizedBox(height: 16),
              Text(
                isAr ? 'الخدمات الصحية الشريكة (قريباً)' : 'Partner Health Services (Coming Soon)',
                textAlign: TextAlign.center,
                style: const TextStyle(fontSize: 23, fontWeight: FontWeight.w900),
              ),
              const SizedBox(height: 12),
              Text(
                isAr
                    ? 'نعمل على اتفاقيات رسمية مع معامل التحاليل ومراكز الأشعة، وسنعلن عنها هنا عند اكتمال الترخيص والتعاقد.'
                    : 'We are working on official agreements with medical analysis laboratories and scan centers, and we will announce them here once licensing and contracts are finalized.',
                textAlign: TextAlign.center,
                style: const TextStyle(color: AppTheme.mutedText, fontSize: 14, height: 1.6),
              ),
              const SizedBox(height: 20),
              OutlinedButton.icon(
                onPressed: null,
                style: OutlinedButton.styleFrom(
                  padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
                  side: BorderSide(color: Colors.white.withOpacity(0.15)),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                ),
                icon: const Icon(Icons.schedule_rounded, size: 17, color: Colors.white54),
                label: Text(
                  isAr ? 'قريبًا' : 'Coming soon',
                  style: const TextStyle(color: Colors.white54, fontWeight: FontWeight.bold),
                ),
              ),
            ],
          ),
        ),
        WebEmergencyFooter(lang: lang),
      ],
    );
  }
}

class TermsView extends StatelessWidget {
  final String lang;
  final String? acceptedAt;
  const TermsView({super.key, required this.lang, this.acceptedAt});

  @override
  Widget build(BuildContext context) {
    final isAr = lang.toLowerCase() == 'ar';
    final sections = isAr
        ? [
            {
              'title': '١. ما هي الخدمة، وما ليست عليه',
              'body':
                  'Nuvira هي خدمة معلومات صحية عامة تساعدك على فهم الموضوعات الصحية اليومية وعرض روابط لمصادر منشورة. Nuvira ليست خدمة طبية، وليست طبيباً، وليست عيادة، ولا تقدم تشخيصاً لحالتك، ولا توصي بخطة علاج أو دواء أو جرعة شخصية، ولا تغني أبداً عن مراجعة الطبيب. في أي حالة طارئة اتصل بخدمات الطوارئ المحلية فوراً.',
            },
            {
              'title': '٢. استقلالية المصادر وعدم وجود تبعية',
              'body':
                  'تُعرض أسماء الجهات الصحية المنشورة (مثل منظمة الصحة العالمية، مايو كلينك، وزارة الصحة السعودية، NHS، أو MedlinePlus) بصفتها مصادر للمعلومات مع روابط صفحاتها فقط. خدمة Nuvira غير تابعة لأي من هذه الجهات ولا تُدار من قِبلها ولا تحمل اعتماداً منها.',
            },
            {
              'title': '٣. البيانات التي يتم تخزينها ومدة الاحتفاظ بها',
              'body':
                  'عند استخدام المحادثة، يُحفظ بريدك الإلكتروني ومحادثاتك في حسابك لتتمكن من الرجوع إليها أو حذفها في أي وقت. كما يُحفظ في جهازك اختيار اللغة وتاريخ ووقت موافقتك على هذه الشروط.',
            },
          ]
        : [
            {
              'title': '1. What this service is, and what it is not',
              'body':
                  'Nuvira is a general health information service that helps you read about everyday health topics and opens links to published reference pages. Nuvira is NOT a medical service, NOT a doctor, and NOT a clinic. It does not diagnose any condition, does not recommend personal treatment plans, medications, or doses, and is not a substitute for consulting a doctor. In an emergency, contact local emergency services immediately.',
            },
            {
              'title': '2. Independent sources and no affiliation',
              'body':
                  'Publisher names (WHO, Mayo Clinic, Saudi Ministry of Health, NHS, MedlinePlus) appear solely as attributed links to external information pages. Nuvira is not operated by, endorsed by, sponsored by, or affiliated with any of these organizations.',
            },
            {
              'title': '3. Data stored and retention',
              'body':
                  'When you sign in and chat, your email and account conversations are saved so you can view or delete them anytime. Your device also stores your language choice and Terms acceptance timestamp.',
            },
          ];

    return ListView(
      padding: const EdgeInsets.fromLTRB(18, 20, 18, 32),
      children: [
        Text(
          isAr ? 'الشروط وإشعار الخصوصية' : 'Terms & Privacy Notice',
          style: const TextStyle(fontSize: 25, fontWeight: FontWeight.w900),
        ),
        if (acceptedAt != null && acceptedAt!.isNotEmpty) ...[
          const SizedBox(height: 12),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: const Color(0xFF092626),
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: AppTheme.turquoise.withOpacity(0.35)),
            ),
            child: Text(
              isAr ? 'تمت الموافقة بتاريخ: $acceptedAt' : 'Accepted on: $acceptedAt',
              style: const TextStyle(color: AppTheme.turquoise, fontSize: 12.5, fontWeight: FontWeight.w600),
            ),
          ),
        ],
        const SizedBox(height: 16),
        ...sections.map(
          (s) => Container(
            margin: const EdgeInsets.only(bottom: 14),
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              gradient: AppTheme.webCardGradient,
              borderRadius: BorderRadius.circular(20),
              border: Border.all(color: Colors.white.withOpacity(0.08)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(s['title']!, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16)),
                const SizedBox(height: 8),
                Text(s['body']!, style: const TextStyle(color: AppTheme.mutedText, fontSize: 13.5, height: 1.55)),
              ],
            ),
          ),
        ),
        WebEmergencyFooter(lang: lang),
      ],
    );
  }
}
