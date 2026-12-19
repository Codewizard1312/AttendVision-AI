import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:attendvision_mobile/main.dart';

void main() {
  testWidgets('Renders institutional login screen', (tester) async {
    await tester.pumpWidget(const ProviderScope(child: AttendVisionApp()));
    expect(find.text('Institutional Sign In'), findsOneWidget);
  });
}
