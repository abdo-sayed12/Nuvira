# Where the app's motion comes from

This is the mobile port of the website's presentation. Every piece below is a
translation of a component that already exists in `frontend/src`, not an
invention, so a later session can check the two side by side instead of
guessing at the intent.

The port keeps the app's structure, navigation and behaviour: same screens,
same `_activePage` switch in `lib/screens/chat_screen.dart`, same chat contract,
same sources/refusal behaviour. Only presentation changed, plus the auth fixes
described at the end.

## The map

| App (Flutter) | Website (React) | What was carried over |
| --- | --- | --- |
| `lib/widgets/aurora_background.dart` | `components/AuroraBackground.tsx` (WebGL shader via `ogl`) | Four sine ribbons with the shader's own numbers: amplitudes 0.24 / 0.18 / 0.28 / 0.34, speeds 0.75 / -0.58 / 0.42 / 0.32, phases 0.3 / 2.2 / 4.6 / 5.8, offsets (-0.04, 0.10), (0.02, -0.18), (0.12, 0.02), (-0.12, -0.05). Ribbon colours 0x03D980 (teal), 0x036BD1 (cyan), 0x571FB8 (violet), 0x2EF2B3 (thin bright line). Base colour 0x01050E, the shader's `vec3(0.002, 0.006, 0.018)`. Time is slowed by 0.18 like `uTime * 0.18`. Per-page tints are `toneValues`: home (1, 1, 1), sources (0.8, 1.25, 0.55), services (1.15, 0.9, 0.9), safety (0.62, 1.15, 1.3). Starfield and vignette match the shader's particle and vignette steps. |
| `lib/widgets/liquid_button.dart` | `components/LiquidButton.tsx` | Spring 150 / damping 24 on the fill radius, the 1.14 radius factor, stretch = `1 + speed * 0.55`, the speed lerp time constant 0.105s, the stretch lerp 0.08s, the ripple's three phases (grow 3.8, recoil 7.8, escape 3.5 with the 1.55 glide), peak scale 0.56-0.65, dip ratio 0.82-0.90, speed multiplier 0.92-1.14, the 130-180 impulse added to the radius velocity on tap, and the inverted label clipped to the blob. Variant colours are the site's CSS variables (`--liquid-fill`, `--liquid-text`, `--liquid-active-text`, `--liquid-border`) for primary, secondary, nav, navActive, ghost and emergency. |
| `lib/widgets/motion_text.dart` (`WaveText`) | `components/AnimatedWaveText.tsx` | Word units for Arabic, character units otherwise; spring entrance (the site's damping 12 / stiffness 100, here an `easeOutBack` with a staggered start), the infinite bob (4px, 3s, 0.8deg, per-unit delay 0.1s). |
| `lib/widgets/motion_text.dart` (`WarpText`) | `components/WarpText.tsx` | `premiumEase` = cubic-bezier(0.22, 1, 0.36, 1); the pointer influence `1 - distance/radius` squared, pull capped at 12px, vertical pull at 0.72 of horizontal, rotation capped at 0.038 rad, scale 1 + 0.045 * falloff, per-frame response 0.18, and the teal glow that grows with displacement. Letter entrance 0.075s apart with a 20px rise. |
| `lib/widgets/motion.dart` (`EntranceIn`) | framer-motion entrances across `pages/*.tsx` and `components/*.tsx` | Fade + rise + slight scale + a short blur, 620ms, `premiumEase`. |
| `lib/widgets/motion.dart` (`PageMotionSwitcher`) | page changes in `App.tsx` / `pages/ChatPage.tsx` | 420ms cross-fade with the incoming page rising 2.2% and settling from 0.992 scale. |
| `lib/widgets/motion.dart` (`TypingDots`) | the chat's thinking state in `components/chat/*` | Three dots with a staggered pulse instead of a spinner. |

## Deliberate differences from the website

- **The aurora is not a per-pixel shader.** A phone cannot afford the WebGL
  fragment shader in Dart, so the same curves are drawn as blurred strokes at
  ~15fps. Colours, amplitudes and speeds are the shader's; the ribbon edge is
  softer than the shader's exponential falloff.
- **No hover.** The site grows the liquid fill on hover and keeps it open while
  the pointer is inside. A phone has no hover, so the fill opens on touch and
  settles after the tap.
- **Arabic is animated per word, not per letter**, exactly as the site does it:
  splitting Arabic letters breaks their joining.
- **The tilt in `WarpText` follows a finger**, not a mouse. On the home hero the
  wave text carries the motion; the warp is used where a title is touched.

## Phone-only cases that were checked

- The aurora pauses when the app leaves the foreground and keeps its phase, so
  returning to the app does not restart the ribbons.
- It repaints at ~15fps and lives in its own `RepaintBoundary`, so scrolling a
  chat list over it does not repaint the background per frame.
- `LiquidButton` re-measures its box while the fill is grown, so the keyboard
  opening over a button cannot leave the fill short of the corners, and a tap
  releases the fill once the callback has run.
- Text effects fall back to whole words for Arabic and inherit the app's
  `Directionality`, so an RTL line animates right to left without breaking the
  joining.

## Not verified here

The app has never been run on a phone by an agent. Everything above is checked
by the analyzer, by unit tests, and by the web build of the same Dart code; how
it feels on the device is Abdo's call.

## The auth fixes that came with this branch

- `android/app/src/main/AndroidManifest.xml` now declares
  `android.permission.INTERNET`. Flutter's template only puts it in the debug and
  profile manifests, so the release APK had no network at all: every Supabase
  call threw and the sign-in form's single catch-all reported "invalid email or
  password, create an account first" for both signing in and signing up. CI now
  fails the build if the release APK loses the permission again
  (`.github/workflows/flutter-apk.yml`, step "Check the release APK can reach the
  network").
- `lib/services/api_service.dart` returns typed `AuthFailure`s instead of one
  generic message, handles the sign-up answer that carries no session (email
  confirmation is on in the project), and can resend the confirmation email.
- `lib/services/auth_rules.dart` holds the password rule the Supabase project
  enforces (8+ characters, upper, lower, digit, symbol) and the message key for
  each failure; `test/auth_rules_test.dart` covers both against the answers the
  live project actually gives.
