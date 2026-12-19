import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/api/api_client.dart';

class PrivacySettingsScreen extends ConsumerStatefulWidget {
  const PrivacySettingsScreen({super.key});
  @override
  ConsumerState<PrivacySettingsScreen> createState() => _PrivacySettingsScreenState();
}

class _PrivacySettingsScreenState extends ConsumerState<PrivacySettingsScreen> {
  String? _message;

  Future<void> _recordConsent({required bool consent, required bool alt}) async {
    await ref.read(apiClientProvider).post('/biometrics/privacy-consent', data: {
      'consent_given': consent,
      'alternative_requested': alt,
    });
    setState(() => _message = alt ? 'Non-biometric alternative requested.' : 'Consent recorded.');
  }

  Future<void> _deleteTemplates() async {
    final res = await ref.read(apiClientProvider).delete('/biometrics/templates/me');
    setState(() => _message = 'Deleted ${res.data['deleted_templates']} template(s). Non-biometric alternative enabled.');
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Privacy & Biometrics')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Text('Biometric Data Notice', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
          const SizedBox(height: 8),
          const Text('Only encrypted numeric facial templates are stored for 1:1 student-initiated verification. Raw photos/videos are discarded immediately. You may opt out or delete your template at any time without academic penalty.'),
          const SizedBox(height: 16),
          ElevatedButton(onPressed: () => _recordConsent(consent: true, alt: false), child: const Text('Grant Biometric Consent')),
          const SizedBox(height: 8),
          OutlinedButton(onPressed: () => _recordConsent(consent: false, alt: true), child: const Text('Request Non-Biometric Alternative')),
          const SizedBox(height: 8),
          TextButton(
            onPressed: _deleteTemplates,
            child: const Text('Delete My Biometric Template', style: TextStyle(color: Colors.red)),
          ),
          if (_message != null) Padding(padding: const EdgeInsets.only(top: 16), child: Text(_message!)),
        ],
      ),
    );
  }
}
