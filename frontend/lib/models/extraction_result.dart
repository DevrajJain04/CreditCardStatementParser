import 'package:intl/intl.dart';

/// Represents the parsed data returned from the backend for a single PDF upload.
class ExtractionData {
  ExtractionData({
    required this.issuer,
    required this.cardLast4,
    required this.statementPeriod,
    required this.paymentDueDate,
    required this.totalBalance,
    required this.minimumDue,
    required this.source,
  });

  final String issuer;
  final String? cardLast4;
  final String? statementPeriod;
  final String? paymentDueDate;
  final String? totalBalance;
  final String? minimumDue;
  final String source;

  factory ExtractionData.fromMap(Map<String, dynamic> map) {
    return ExtractionData(
      issuer: (map['issuer'] ?? map['issuer_name'] ?? 'Unknown').toString(),
      cardLast4: _nullableString(
        map['card_last4'] ?? map['card_last_4_digits'],
      ),
      statementPeriod: _nullableString(map['statement_period']),
      paymentDueDate: _nullableString(map['payment_due_date']),
      totalBalance: _nullableString(
        map['total_balance'] ?? map['total_balance_due'],
      ),
      minimumDue: _nullableString(
        map['minimum_due'] ?? map['minimum_amount_due'],
      ),
      source: _nullableString(map['source']) ?? 'unknown',
    );
  }

  Map<String, String?> asDisplayMap() {
    return {
      'Issuer': issuer,
      'Card Last 4': cardLast4,
      'Statement Period': statementPeriod,
      'Payment Due Date': paymentDueDate,
      'Total Balance': totalBalance,
      'Minimum Due': minimumDue,
      'Source': source,
    };
  }

  static String? _nullableString(dynamic value) {
    if (value == null) return null;
    final text = value.toString().trim();
    return text.isEmpty ? null : text;
  }
}

/// Combines the parsed data with some client-side metadata for display.
class ExtractionResult {
  ExtractionResult({
    required this.filename,
    required this.uploadedAt,
    required this.data,
  });

  final String filename;
  final DateTime uploadedAt;
  final ExtractionData data;

  factory ExtractionResult.fromBackend({
    required String filename,
    required Map<String, dynamic> payload,
  }) {
    return ExtractionResult(
      filename: filename,
      uploadedAt: DateTime.now(),
      data: ExtractionData.fromMap(payload),
    );
  }

  String get uploadedAtLabel =>
      DateFormat('MMM d, yyyy • HH:mm').format(uploadedAt);

  Map<String, String?> get displayFields => data.asDisplayMap();
}
