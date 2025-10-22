import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';

import '../models/extraction_result.dart';

class ApiException implements Exception {
  ApiException(this.message, {this.statusCode});
  final String message;
  final int? statusCode;

  @override
  String toString() =>
      'ApiException(statusCode: $statusCode, message: $message)';
}

class ApiService {
  ApiService(this.baseUrl);

  final String baseUrl;

  Uri _uploadUri() => Uri.parse('$baseUrl/upload');

  Future<ExtractionResult> uploadPdf({
    required Uint8List fileBytes,
    required String filename,
  }) async {
    final request = http.MultipartRequest('POST', _uploadUri());
    final multipartFile = http.MultipartFile.fromBytes(
      'pdf',
      fileBytes,
      filename: filename,
      contentType: MediaType('application', 'pdf'),
    );
    request.files.add(multipartFile);

    final streamedResponse = await request.send();
    final response = await http.Response.fromStream(streamedResponse);

    if (response.statusCode != 200) {
      throw ApiException(
        'Upload failed with status ${response.statusCode}',
        statusCode: response.statusCode,
      );
    }

    final Map<String, dynamic> decoded;
    try {
      decoded = jsonDecode(response.body) as Map<String, dynamic>;
    } catch (e) {
      throw ApiException(
        'Could not parse server response: $e',
        statusCode: response.statusCode,
      );
    }

    if (!decoded.containsKey('data')) {
      throw ApiException(
        'Response did not include parsed data',
        statusCode: response.statusCode,
      );
    }

    final payload = Map<String, dynamic>.from(decoded['data'] as Map);
    return ExtractionResult.fromBackend(filename: filename, payload: payload);
  }
}
