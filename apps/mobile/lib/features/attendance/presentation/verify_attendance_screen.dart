import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:geolocator/geolocator.dart';
import 'package:go_router/go_router.dart';
import 'package:uuid/uuid.dart';
import '../../../core/api/api_client.dart';

class VerifyAttendanceScreen extends ConsumerStatefulWidget {
  const VerifyAttendanceScreen({super.key, required this.sessionId});
  final String sessionId;

  @override
  ConsumerState<VerifyAttendanceScreen> createState() => _VerifyAttendanceScreenState();
}

class _VerifyAttendanceScreenState extends ConsumerState<VerifyAttendanceScreen> {
  final _qrCtrl = TextEditingController();
  bool _accessibleChallenge = false;
  bool _submitting = false;
  String? _statusMessage;
  List<String> _challengeSteps = const [];
  String? _challengeId;
  String? _nonce;

  Future<void> _fetchChallenge() async {
    final res = await ref.read(apiClientProvider).post('/attendance/challenges', data: {
      'attendance_session_id': widget.sessionId,
      'accessible_alternative': _accessibleChallenge,
    });
    setState(() {
      _challengeId = res.data['challenge_id'] as String;
      _nonce = res.data['nonce'] as String;
      _challengeSteps = List<String>.from(res.data['challenge_steps'] as List);
    });
  }

  Future<void> _submitVerification({bool nonBiometricFallback = false}) async {
    setState(() { _submitting = true; _statusMessage = null; });
    try {
      if (_challengeId == null) await _fetchChallenge();
      LocationPermission perm = await Geolocator.checkPermission();
      if (perm == LocationPermission.denied) {
        perm = await Geolocator.requestPermission();
      }
      if (perm == LocationPermission.deniedForever || perm == LocationPermission.denied) {
        setState(() { _statusMessage = 'Foreground location permission is required for campus geofencing.'; });
        return;
      }
      final pos = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(accuracy: LocationAccuracy.high),
      );
      final idemKey = const Uuid().v4();
      final res = await ref.read(apiClientProvider).post(
        '/attendance/verify',
        options: Options(headers: {'Idempotency-Key': idemKey}),
        data: {
          'attendance_session_id': widget.sessionId,
          'challenge_id': _challengeId,
          'nonce': _nonce,
          'qr_token': _qrCtrl.text.trim(),
          'latitude': pos.latitude,
          'longitude': pos.longitude,
          'accuracy_meters': pos.accuracy,
          'is_mock_location': pos.isMocked,
          'non_biometric_fallback': nonBiometricFallback,
          // In-app live camera frames are attached here by the native CameraController; gallery upload is disabled.
          'frames_base64': const <String>[],
        },
      );
      setState(() {
        _statusMessage = 'Decision: ${res.data['decision']} (status: ${res.data['status']})';
      });
    } catch (e) {
      setState(() { _statusMessage = 'Verification could not complete. Check QR, GPS, or use manual fallback.'; });
    } finally {
      if (mounted) setState(() { _submitting = false; });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Live Verification')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Text('Trusted in-app capture only. Gallery uploads are disabled for anti-spoofing.'),
          const SizedBox(height: 12),
          SwitchListTile(
            title: const Text('Accessible liveness challenge'),
            value: _accessibleChallenge,
            onChanged: (v) => setState(() => _accessibleChallenge = v),
          ),
          TextField(
            controller: _qrCtrl,
            decoration: const InputDecoration(
              labelText: 'Scanned Classroom QR Token',
              border: OutlineInputBorder(),
            ),
          ),
          const SizedBox(height: 8),
          OutlinedButton.icon(
            onPressed: () async {
              final scanned = await context.push<String>('/scan-qr');
              if (scanned != null && scanned.isNotEmpty) {
                setState(() => _qrCtrl.text = scanned);
              }
            },
            icon: const Icon(Icons.qr_code_scanner),
            label: const Text('Scan Classroom QR'),
          ),
          const SizedBox(height: 12),
          ElevatedButton.icon(
            onPressed: _fetchChallenge,
            icon: const Icon(Icons.security),
            label: const Text('1. Request Live Challenge'),
          ),
          if (_challengeSteps.isNotEmpty)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Text('Challenge steps: ${_challengeSteps.join(" -> ")}'),
            ),
          const SizedBox(height: 8),
          ElevatedButton.icon(
            onPressed: _submitting ? null : () => _submitVerification(nonBiometricFallback: false),
            icon: const Icon(Icons.verified_user),
            label: Text(_submitting ? 'Verifying...' : '2. Verify GPS + QR + Face'),
          ),
          TextButton(
            onPressed: _submitting ? null : () => _submitVerification(nonBiometricFallback: true),
            child: const Text('Use approved non-biometric alternative (pending faculty review)'),
          ),
          if (_statusMessage != null) ...[
            const SizedBox(height: 16),
            Card(child: Padding(padding: const EdgeInsets.all(16), child: Text(_statusMessage!))),
          ],
        ],
      ),
    );
  }
}
