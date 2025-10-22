import 'package:flutter/foundation.dart';

/// Extremely lightweight auth state. For now we keep credentials in-memory to
/// unblock UX work; wire up to a real identity service later.
class AuthProvider extends ChangeNotifier {
  final Map<String, String> _userStore = <String, String>{};
  String? _currentEmail;
  String? _errorMessage;

  String? get currentEmail => _currentEmail;
  bool get isAuthenticated => _currentEmail != null;
  String? get errorMessage => _errorMessage;

  Future<bool> login(String email, String password) async {
    final normalizedEmail = email.trim().toLowerCase();
    if (normalizedEmail.isEmpty || password.isEmpty) {
      _errorMessage = 'Email and password are required.';
      notifyListeners();
      return false;
    }

    // Auto-provision a user if unknown; otherwise validate password.
    final existing = _userStore[normalizedEmail];
    if (existing != null && existing != password) {
      _errorMessage = 'Incorrect password. Please try again.';
      notifyListeners();
      return false;
    }

    _userStore[normalizedEmail] = password;
    _currentEmail = normalizedEmail;
    _errorMessage = null;
    notifyListeners();
    return true;
  }

  void logout() {
    _currentEmail = null;
    _errorMessage = null;
    notifyListeners();
  }

  void clearError() {
    if (_errorMessage != null) {
      _errorMessage = null;
      notifyListeners();
    }
  }
}
