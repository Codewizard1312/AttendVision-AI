import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/api/api_client.dart';

final timetableProvider = FutureProvider<List<dynamic>>((ref) async {
  final res = await ref.read(apiClientProvider).get('/students/me/timetable');
  return List<dynamic>.from(res.data['items'] as List);
});

class TimetableScreen extends ConsumerWidget {
  const TimetableScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final tt = ref.watch(timetableProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Weekly Timetable')),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(timetableProvider),
        child: tt.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (e, _) => Center(child: Text('Unable to load timetable: $e')),
          data: (items) {
            if (items.isEmpty) {
              return const Center(child: Text('No timetable entries scheduled.'));
            }
            return ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: items.length,
              separatorBuilder: (_, __) => const SizedBox(height: 8),
              itemBuilder: (_, idx) {
                final entry = items[idx] as Map<String, dynamic>;
                return Card(
                  child: ListTile(
                    leading: CircleAvatar(
                      child: Text((entry['day_name'] as String).substring(0, 3)),
                    ),
                    title: Text('${entry['subject_code']} — ${entry['subject_name']}'),
                    subtitle: Text('${entry['day_name']} · ${entry['start_time']}–${entry['end_time']} · Room ${entry['classroom'] ?? "TBA"}'),
                  ),
                );
              },
            );
          },
        ),
      ),
    );
  }
}
