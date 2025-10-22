import 'package:flutter/foundation.dart';

import '../models/extraction_result.dart';

class ExtractionProvider extends ChangeNotifier {
  final Map<String, List<ExtractionResult>> _userHistory =
      <String, List<ExtractionResult>>{};

  List<ExtractionResult> historyFor(String email) {
    return List<ExtractionResult>.unmodifiable(
      _userHistory[email] ?? const <ExtractionResult>[],
    );
  }

  void addResult(String email, ExtractionResult result) {
    final list = _userHistory.putIfAbsent(email, () => <ExtractionResult>[]);
    list.insert(0, result);
    notifyListeners();
  }

  void clearFor(String email) {
    if (_userHistory.containsKey(email)) {
      _userHistory.remove(email);
      notifyListeners();
    }
  }
}
