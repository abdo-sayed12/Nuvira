# nuvira_mobile

A new Flutter project.

## Getting Started

This project is a starting point for a Flutter application.

A few resources to get you started if this is your first Flutter project:

- [Learn Flutter](https://docs.flutter.dev/get-started/learn-flutter)
- [Write your first Flutter app](https://docs.flutter.dev/get-started/codelab)
- [Flutter learning resources](https://docs.flutter.dev/reference/learning-resources)

For help getting started with Flutter development, view the
[online documentation](https://docs.flutter.dev/), which offers tutorials,
samples, guidance on mobile development, and a full API reference.

## Running it

The app no longer compiles any address or key into its source. Pass them at
build time:

```bash
flutter run \
  --dart-define=API_BASE_URL=http://192.168.1.20:8000 \
  --dart-define=SUPABASE_URL=https://your-project.supabase.co \
  --dart-define=SUPABASE_ANON_KEY=<the anon key from Supabase>
```

`API_BASE_URL` is the backend. The default is `http://10.0.2.2:8000`, which is
how the Android emulator reaches a server on the same machine. A real phone
needs the laptop's LAN address (same Wi-Fi) or a deployed URL: `127.0.0.1` and
`10.0.2.2` mean nothing to a phone.

The Supabase anon key is public by design; it is the key a phone is meant to
hold. The service role key is never used by the app.

Without `SUPABASE_URL` and `SUPABASE_ANON_KEY` the app cannot sign anyone in,
and it says so instead of falling back to a local password store.
