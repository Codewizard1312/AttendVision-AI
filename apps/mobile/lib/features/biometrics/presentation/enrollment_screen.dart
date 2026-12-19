import 'dart:convert';
import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/api/api_client.dart';

class BiometricEnrollmentScreen extends ConsumerStatefulWidget {
  const BiometricEnrollmentScreen({super.key});
  @override
  ConsumerState<BiometricEnrollmentScreen> createState() => _BiometricEnrollmentScreenState();
}

class _BiometricEnrollmentScreenState extends ConsumerState<BiometricEnrollmentScreen> {
  CameraController? _camera;
  bool _busy = false;
  String? _status;

  Future<void> _initFrontCamera() async {
    final cameras = await availableCameras();
    final front = cameras.firstWhere(
      (c) => c.lensDirection == CameraLensDirection.front,
      orElse: () => cameras.first,
    );
    final ctrl = CameraController(front, ResolutionPreset.medium, enableAudio: false);
    await ctrl.initialize();
    if (!mounted) return;
    setState(() => _camera = ctrl);
  }

  Future<void> _captureAndEnroll() async {
    final cam = _camera;
    if (cam == null || !cam.value.isInitialized) return;
    setState(() { _busy = true; _status = 'Starting enrollment session...'; });
    try {
      final start = await ref.read(apiClientProvider).post('/biometrics/enrollment/start');
      final enrollmentId = start.data['enrollment_id'] as String;
      final frames = <String>[];
      for (var i = 0; i < 4; i++) {
        final file = await cam.takePicture();
        final bytes = await file.readAsBytes();
        frames.add('data:image/jpeg;base64,${base64Encode(bytes)}');
        if (i < 3) await Future<void>.delayed(const Duration(milliseconds: 350));
      }
      final res = await ref.read(apiClientProvider).post('/biometrics/enrollment/complete', data: {
        'enrollment_id': enrollmentId,
        'frames_base64': frames,
      });
      setState(() {
        _status = res.data['accepted'] == true
            ? 'Enrollment complete! Template v${res.data['template_version']} saved securely.'
            : 'Rejected: ${(res.data['issues'] as List).join(', ')}';
      });
    } catch (_) {
      setState(() => _status = 'Ensure privacy consent is granted before biometric enrollment.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  void dispose() {
    _camera?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final cam = _camera;
    return Scaffold(
      appBar: AppBar(title: const Text('Live Face Enrollment')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Text('Trusted front camera only. Gallery uploads are disabled. Raw images are discarded after template generation.'),
          const SizedBox(height: 12),
          if (cam != null && cam.value.isInitialized)
            AspectRatio(aspectRatio: cam.value.aspectRatio, child: CameraPreview(cam))
          else
            ElevatedButton.icon(
              onPressed: _initFrontCamera,
              icon: const Icon(Icons.camera_front),
              label: const Text('Open Front Camera'),
            ),
          const SizedBox(height: 16),
          ElevatedButton(
            onPressed: (_busy || cam == null) ? null : _captureAndEnroll,
            child: Text(_busy ? 'Processing 4 live frames...' : 'Capture 4 Frames & Enroll'),
          ),
          if (_status != null) Padding(padding: const EdgeInsets.only(top: 16), child: Text(_status!)),
        ],
      ),
    );
  }
}
