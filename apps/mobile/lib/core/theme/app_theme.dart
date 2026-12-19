import 'package:flutter/material.dart';

class AppTheme {
  static const Color navy = Color(0xFF0B162C);
  static const Color indigo = Color(0xFF4F46E5);
  static const Color emerald = Color(0xFF059669);
  static const Color amber = Color(0xFFD97706);

  static ThemeData get light => ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(
          seedColor: indigo,
          primary: indigo,
          secondary: emerald,
          surface: Colors.white,
        ),
        scaffoldBackgroundColor: const Color(0xFFF8FAFC),
        appBarTheme: const AppBarTheme(
          backgroundColor: navy,
          foregroundColor: Colors.white,
          elevation: 0,
        ),
      );

  static ThemeData get dark => ThemeData(
        useMaterial3: true,
        brightness: Brightness.dark,
        colorScheme: ColorScheme.fromSeed(
          brightness: Brightness.dark,
          seedColor: indigo,
          primary: indigo,
          secondary: emerald,
          surface: const Color(0xFF0F1A30),
        ),
        scaffoldBackgroundColor: const Color(0xFF070E1C),
      );
}
