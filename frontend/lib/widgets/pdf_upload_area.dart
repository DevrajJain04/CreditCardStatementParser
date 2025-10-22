import 'dart:async';
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_dropzone/flutter_dropzone.dart';

typedef PdfSelectedCallback =
    Future<void> Function(String filename, Uint8List bytes);

class PdfUploadArea extends StatefulWidget {
  const PdfUploadArea({
    super.key,
    required this.onPdfSelected,
    required this.isUploading,
  });

  final PdfSelectedCallback onPdfSelected;
  final bool isUploading;

  @override
  State<PdfUploadArea> createState() => _PdfUploadAreaState();
}

class _PdfUploadAreaState extends State<PdfUploadArea> {
  DropzoneViewController? _dropzoneController;
  bool _highlight = false;
  String? _statusMessage;

  Future<void> _handleDrop(dynamic event) async {
    if (_dropzoneController == null) return;
    setState(() => _statusMessage = null);
    final mime = (await _dropzoneController!.getFileMIME(event)).toLowerCase();
    if (!mime.contains('pdf')) {
      setState(() => _statusMessage = 'Please drop PDF files only.');
      return;
    }
    final name = await _dropzoneController!.getFilename(event);
    final data = await _dropzoneController!.getFileData(event);
    await widget.onPdfSelected(name, data);
  }

  Future<void> _pickFile() async {
    setState(() => _statusMessage = null);
    final result = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: const <String>['pdf'],
      withData: true,
      withReadStream: true,
    );
    if (result == null || result.files.isEmpty) {
      return;
    }
    final file = result.files.single;
    final bytes = await _extractBytes(file);
    if (bytes == null) {
      setState(() => _statusMessage = 'Could not read the selected PDF.');
      return;
    }
    await widget.onPdfSelected(file.name, bytes);
  }

  Future<Uint8List?> _extractBytes(PlatformFile file) async {
    if (file.bytes != null) {
      return Uint8List.fromList(file.bytes!);
    }
    final stream = file.readStream;
    if (stream == null) {
      return null;
    }
    final builder = BytesBuilder(copy: false);
    final completer = Completer<Uint8List?>();
    stream.listen(
      builder.add,
      onDone: () => completer.complete(builder.takeBytes()),
      onError: (Object error, StackTrace stack) =>
          completer.completeError(error, stack),
      cancelOnError: true,
    );
    try {
      final result = await completer.future;
      return result;
    } catch (_) {
      return null;
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final borderColor = _highlight
        ? theme.colorScheme.primary
        : theme.dividerColor;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        if (kIsWeb)
          SizedBox(
            height: 220,
            child: Stack(
              children: <Widget>[
                DropzoneView(
                  onCreated: (controller) => _dropzoneController = controller,
                  operation: DragOperation.copy,
                  mime: const <String>['application/pdf'],
                  onDropFile: (file) async {
                    setState(() => _highlight = false);
                    await _handleDrop(file);
                  },
                  onHover: () => setState(() => _highlight = true),
                  onLeave: () => setState(() => _highlight = false),
                ),
                AnimatedContainer(
                  duration: const Duration(milliseconds: 200),
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(
                      color: borderColor,
                      width: 2,
                      style: BorderStyle.solid,
                    ),
                    color: theme.colorScheme.surfaceContainerHighest,
                  ),
                  alignment: Alignment.center,
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: <Widget>[
                      Icon(
                        Icons.picture_as_pdf,
                        size: 48,
                        color: theme.colorScheme.primary,
                      ),
                      const SizedBox(height: 12),
                      Text(
                        'Drag a PDF here or use the button',
                        style: theme.textTheme.titleMedium,
                      ),
                      const SizedBox(height: 8),
                      Text(
                        'Only PDF files are accepted.',
                        style: theme.textTheme.bodySmall,
                      ),
                    ],
                  ),
                ),
              ],
            ),
          )
        else
          Container(
            width: double.infinity,
            padding: const EdgeInsets.all(24),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: borderColor, width: 2),
              color: theme.colorScheme.surfaceContainerHighest,
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: <Widget>[
                Icon(
                  Icons.picture_as_pdf,
                  size: 48,
                  color: theme.colorScheme.primary,
                ),
                const SizedBox(height: 12),
                Text('Choose PDF', style: theme.textTheme.titleMedium),
                const SizedBox(height: 8),
                Text(
                  'Drag & drop is currently available on web only.',
                  style: theme.textTheme.bodySmall,
                  textAlign: TextAlign.center,
                ),
              ],
            ),
          ),
        const SizedBox(height: 16),
        ElevatedButton.icon(
          onPressed: widget.isUploading ? null : _pickFile,
          icon: const Icon(Icons.upload_file),
          label: const Text('Upload PDF'),
        ),
        if (widget.isUploading) ...<Widget>[
          const SizedBox(height: 12),
          Row(
            children: const <Widget>[
              SizedBox(
                width: 20,
                height: 20,
                child: CircularProgressIndicator(strokeWidth: 2),
              ),
              SizedBox(width: 12),
              Text('Uploading...'),
            ],
          ),
        ],
        if (_statusMessage != null) ...<Widget>[
          const SizedBox(height: 12),
          Text(
            _statusMessage!,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.error,
            ),
          ),
        ],
      ],
    );
  }
}
