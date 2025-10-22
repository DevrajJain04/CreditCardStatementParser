class AppConfig {
  AppConfig._();

  /// Base URL for the backend API. Override with `--dart-define=BACKEND_BASE_URL=https://example.com` at build time.
  static const String backendBaseUrl = String.fromEnvironment(
    'BACKEND_BASE_URL',
    defaultValue: 'http://localhost:8000',
  );
}
