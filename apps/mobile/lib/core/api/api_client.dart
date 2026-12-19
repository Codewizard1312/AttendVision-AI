import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../config/app_config.dart';
import '../storage/secure_storage.dart';

final tokenStorageProvider = Provider((ref) => SecureTokenStorage());

final apiClientProvider = Provider<Dio>((ref) {
  final storage = ref.watch(tokenStorageProvider);
  final dio = Dio(BaseOptions(
    baseUrl: AppConfig.apiBaseUrl,
    connectTimeout: const Duration(seconds: 10),
    receiveTimeout: const Duration(seconds: 15),
    headers: {'Content-Type': 'application/json'},
  ));

  dio.interceptors.add(InterceptorsWrapper(
    onRequest: (options, handler) async {
      final token = await storage.getAccessToken();
      if (token != null && token.isNotEmpty) {
        options.headers['Authorization'] = 'Bearer $token';
      }
      handler.next(options);
    },
    onError: (error, handler) async {
      if (error.response?.statusCode == 401 && !error.requestOptions.path.contains('/auth/')) {
        final refresh = await storage.getRefreshToken();
        if (refresh != null) {
          try {
            final res = await Dio(BaseOptions(baseUrl: AppConfig.apiBaseUrl))
                .post('/auth/refresh', data: {'refresh_token': refresh});
            final newAccess = res.data['access_token'] as String;
            final newRefresh = res.data['refresh_token'] as String;
            await storage.saveTokens(accessToken: newAccess, refreshToken: newRefresh);
            error.requestOptions.headers['Authorization'] = 'Bearer $newAccess';
            return handler.resolve(await dio.fetch(error.requestOptions));
          } catch (_) {
            await storage.clear();
          }
        }
      }
      handler.next(error);
    },
  ));
  return dio;
});
