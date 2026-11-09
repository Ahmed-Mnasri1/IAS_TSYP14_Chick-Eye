import 'package:cloud_firestore/cloud_firestore.dart';

/// users/{uid}.fcm_tokens: where the bridge finds this person's phones.
class PushTokens {
  PushTokens(this._db, this.uid);

  static const _maxTokens = 10; // the limit in firestore.rules

  final FirebaseFirestore _db;
  final String uid;

  Future<void> save(String token) async {
    final ref = _db.doc('users/$uid');
    final current = (await ref.get()).data()?['fcm_tokens'] as List?;
    final tokens = List<String>.from(current ?? const [])
      ..remove(token)
      ..add(token);
    final kept = tokens.length > _maxTokens
        ? tokens.sublist(tokens.length - _maxTokens)
        : tokens;
    await ref.set(
        {'fcm_tokens': kept, 'updated_at': FieldValue.serverTimestamp()});
  }
}
