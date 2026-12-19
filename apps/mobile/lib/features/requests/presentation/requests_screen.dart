import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/api/api_client.dart';

final leaveRequestsProvider = FutureProvider<List<dynamic>>((ref) async {
  final res = await ref.read(apiClientProvider).get('/students/me/leave-requests');
  return List<dynamic>.from(res.data['items'] as List);
});

class RequestsScreen extends ConsumerStatefulWidget {
  const RequestsScreen({super.key});
  @override
  ConsumerState<RequestsScreen> createState() => _RequestsScreenState();
}

class _RequestsScreenState extends ConsumerState<RequestsScreen> {
  final _reasonCtrl = TextEditingController();
  String _leaveType = 'medical';
  DateTime _startDate = DateTime.now();
  DateTime _endDate = DateTime.now();
  bool _submitting = false;

  String _fmt(DateTime d) => d.toIso8601String().split('T').first;

  Future<void> _submitLeave() async {
    if (_reasonCtrl.text.trim().length < 5) return;
    setState(() => _submitting = true);
    try {
      await ref.read(apiClientProvider).post('/students/me/leave-requests', data: {
        'start_date': _fmt(_startDate),
        'end_date': _fmt(_endDate),
        'leave_type': _leaveType,
        'reason': _reasonCtrl.text.trim(),
      });
      _reasonCtrl.clear();
      ref.invalidate(leaveRequestsProvider);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Leave request submitted.')),
        );
      }
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final leaves = ref.watch(leaveRequestsProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Leave & Correction Requests')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Text('Submit Leave Request', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
          const SizedBox(height: 8),
          DropdownButtonFormField<String>(
            initialValue: _leaveType,
            decoration: const InputDecoration(labelText: 'Leave Type', border: OutlineInputBorder()),
            items: const [
              DropdownMenuItem(value: 'medical', child: Text('Medical')),
              DropdownMenuItem(value: 'academic', child: Text('Academic')),
              DropdownMenuItem(value: 'personal', child: Text('Personal')),
              DropdownMenuItem(value: 'emergency', child: Text('Emergency')),
            ],
            onChanged: (v) => setState(() => _leaveType = v ?? 'medical'),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: OutlinedButton(
                  onPressed: () async {
                    final picked = await showDatePicker(
                      context: context, initialDate: _startDate,
                      firstDate: DateTime(2024), lastDate: DateTime(2030),
                    );
                    if (picked != null) setState(() => _startDate = picked);
                  },
                  child: Text('From: ${_fmt(_startDate)}'),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: OutlinedButton(
                  onPressed: () async {
                    final picked = await showDatePicker(
                      context: context, initialDate: _endDate,
                      firstDate: _startDate, lastDate: DateTime(2030),
                    );
                    if (picked != null) setState(() => _endDate = picked);
                  },
                  child: Text('To: ${_fmt(_endDate)}'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _reasonCtrl,
            maxLines: 3,
            decoration: const InputDecoration(labelText: 'Reason (min 5 chars)', border: OutlineInputBorder()),
          ),
          const SizedBox(height: 12),
          ElevatedButton(
            onPressed: _submitting ? null : _submitLeave,
            child: Text(_submitting ? 'Submitting...' : 'Submit Leave Request'),
          ),
          const SizedBox(height: 24),
          const Text('Recent Leave Requests', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
          const SizedBox(height: 8),
          leaves.when(
            loading: () => const LinearProgressIndicator(),
            error: (e, _) => Text('Failed to load leave history: $e'),
            data: (items) => Column(
              children: items.map((r) {
                final m = r as Map<String, dynamic>;
                return Card(
                  child: ListTile(
                    title: Text('${m['leave_type']} (${m['start_date']} to ${m['end_date']})'),
                    subtitle: Text(m['reason'] as String),
                    trailing: Chip(label: Text(m['status'] as String)),
                  ),
                );
              }).toList(),
            ),
          ),
        ],
      ),
    );
  }
}
