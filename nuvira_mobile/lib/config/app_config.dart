/// Where the app talks to, and with which Supabase project.
///
/// Nothing secret is compiled into the source. Pass the values at build time:
///
///   flutter run \
///     --dart-define=API_BASE_URL=http://192.168.1.20:8000 \
///     --dart-define=SUPABASE_URL=https://your-project.supabase.co \
///     --dart-define=SUPABASE_ANON_KEY=eyJhbGciOi...
///
/// The Supabase anon key is public by design: it is the key a browser or a phone
/// is meant to hold. The service role key is never used by the app.
class AppConfig {
  /// Backend base URL. Defaults to the address the Android emulator uses to
  /// reach a server on the same machine; a real phone needs the machine's LAN
  /// address or a deployed URL.
  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000',
  );

  static const String supabaseUrl = String.fromEnvironment('SUPABASE_URL');

  static const String supabaseAnonKey = String.fromEnvironment('SUPABASE_ANON_KEY');

  /// True when the app has enough configuration to sign a user in.
  static bool get isConfigured =>
      supabaseUrl.isNotEmpty && supabaseAnonKey.isNotEmpty;
}
