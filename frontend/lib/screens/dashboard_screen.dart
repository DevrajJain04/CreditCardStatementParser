import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../config.dart';
import '../models/extraction_result.dart';
import '../providers/auth_provider.dart';
import '../providers/extraction_provider.dart';
import '../services/api_service.dart';
import '../widgets/extraction_result_card.dart';
import '../widgets/pdf_upload_area.dart';

class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  bool _isUploading = false;
  String? _uploadError;

  Future<void> _handlePdfSelected(String filename, Uint8List bytes) async {
    final auth = context.read<AuthProvider>();
    final history = context.read<ExtractionProvider>();
    if (!auth.isAuthenticated || auth.currentEmail == null) {
      setState(() => _uploadError = 'Please sign in first.');
      return;
    }

    setState(() {
      _isUploading = true;
      _uploadError = null;
    });

    final service = ApiService(AppConfig.backendBaseUrl);
    try {
      final result = await service.uploadPdf(
        fileBytes: bytes,
        filename: filename,
      );
      history.addResult(auth.currentEmail!, result);
    } on ApiException catch (e) {
      setState(() => _uploadError = e.message);
    } catch (e) {
      setState(() => _uploadError = 'Unexpected error: $e');
    } finally {
      if (mounted) {
        setState(() => _isUploading = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthProvider>();
    final history = context.watch<ExtractionProvider>();
    final results = auth.currentEmail != null
        ? history.historyFor(auth.currentEmail!)
        : const <ExtractionResult>[];

    return Scaffold(
      appBar: AppBar(
        title: const Text('SureCC Parser Dashboard'),
        actions: <Widget>[
          if (auth.currentEmail != null)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Center(
                child: Text(
                  auth.currentEmail!,
                  style: Theme.of(context).textTheme.bodyMedium,
                ),
              ),
            ),
          IconButton(
            tooltip: 'Sign out',
            onPressed: () => context.read<AuthProvider>().logout(),
            icon: const Icon(Icons.logout),
          ),
        ],
      ),
      body: LayoutBuilder(
        builder: (context, constraints) {
          final isWide = constraints.maxWidth > 900;
          return SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 1100),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: <Widget>[
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: <Widget>[
                        Expanded(
                          flex: isWide ? 3 : 1,
                          child: Card(
                            elevation: 2,
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(16),
                            ),
                            child: Padding(
                              padding: const EdgeInsets.all(24),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: <Widget>[
                                  Text(
                                    'Upload document',
                                    style: Theme.of(
                                      context,
                                    ).textTheme.headlineSmall,
                                  ),
                                  const SizedBox(height: 12),
                                  Text(
                                    'Drag a PDF in or choose a file. We will send it to the parser and show the extracted data.',
                                    style: Theme.of(
                                      context,
                                    ).textTheme.bodyMedium,
                                  ),
                                  const SizedBox(height: 24),
                                  PdfUploadArea(
                                    onPdfSelected: _handlePdfSelected,
                                    isUploading: _isUploading,
                                  ),
                                  if (_uploadError != null) ...<Widget>[
                                    const SizedBox(height: 16),
                                    Text(
                                      _uploadError!,
                                      style: Theme.of(context)
                                          .textTheme
                                          .bodyMedium
                                          ?.copyWith(
                                            color: Theme.of(
                                              context,
                                            ).colorScheme.error,
                                          ),
                                    ),
                                  ],
                                ],
                              ),
                            ),
                          ),
                        ),
                        if (isWide) const SizedBox(width: 24),
                        if (isWide)
                          Expanded(flex: 2, child: _buildHelperCard(context)),
                      ],
                    ),
                    if (!isWide) const SizedBox(height: 24),
                    if (!isWide) _buildHelperCard(context),
                    const SizedBox(height: 32),
                    Text(
                      'Previous extractions',
                      style: Theme.of(context).textTheme.headlineSmall,
                    ),
                    const SizedBox(height: 16),
                    if (results.isEmpty)
                      _buildEmptyState(context)
                    else
                      Column(
                        children: results
                            .map(
                              (result) => Padding(
                                padding: const EdgeInsets.only(bottom: 16),
                                child: ExtractionResultCard(result: result),
                              ),
                            )
                            .toList(),
                      ),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _buildEmptyState(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Theme.of(context).dividerColor),
      ),
      child: Column(
        children: <Widget>[
          const Icon(Icons.history, size: 40),
          const SizedBox(height: 12),
          Text(
            'No results yet. Upload your first PDF!',
            style: Theme.of(context).textTheme.bodyMedium,
          ),
        ],
      ),
    );
  }

  Widget _buildHelperCard(BuildContext context) {
    return Card(
      elevation: 1,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Text('Tips', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 12),
            const ListTile(
              contentPadding: EdgeInsets.zero,
              leading: Icon(Icons.verified),
              title: Text('Upload credit card statements in PDF format only'),
            ),
            const ListTile(
              contentPadding: EdgeInsets.zero,
              leading: Icon(Icons.cloud_upload),
              title: Text(
                'Uploads are sent straight to the FastAPI parser backend',
              ),
            ),
            const ListTile(
              contentPadding: EdgeInsets.zero,
              leading: Icon(Icons.lock),
              title: Text(
                'Data stays in this session only—avoid entering real accounts',
              ),
            ),
          ],
        ),
      ),
    );
  }
}
