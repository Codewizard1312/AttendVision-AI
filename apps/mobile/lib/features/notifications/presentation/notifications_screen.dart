import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/api/api_client.dart';

final notificationsProvider = FutureProvider<List<dynamic>>((ref) async {
  final res = await ref.read(apiClientProvider).get('/notifications');
  return List<dynamic>.from(res.data['items'] as List);
});

class NotificationsScreen extends ConsumerWidget {
  const NotificationsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final notes = ref.watch(notificationsProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Notifications')),
      body: RefreshIndicator(
        onRefresh: () async => ref.invalidate(notificationsProvider),
        child: notes.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (e, _) => Center(child: Text('Unable to load notifications: $e')),
          data: (items) {
            if (items.isEmpty) {
              return const Center(child: Text('No notifications yet.'));
            }
            return ListView.builder(
              padding: const EdgeInsets.all(12),
              itemCount: items.length,
              itemBuilder: (_, idx) {
                final n = items[idx] as Map<String, dynamic>;
                final isRead = n['is_read'] == true;
                return Card(
                  child: ListTile(
                    leading: Icon(
                      isRead ? Icons.mark_email_read_outlined : Icons.notifications_active,
                      color: isRead ? Colors.grey : Theme.of(context).colorScheme.primary,
                    ),
                    title: Text(n['title'] as String, style: TextStyle(fontWeight: isRead ? FontWeight.normal : FontWeight.bold)),
                    subtitle: Text(n['body'] as String),
                    onTap: isRead
                        ? null
                        : () async {
                            await ref.read(apiClientProvider).post('/notifications/${n['id']}/read');
                            ref.invalidate(notificationsProvider);
                          },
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
