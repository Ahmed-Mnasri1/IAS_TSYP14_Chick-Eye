import 'package:cloud_firestore/cloud_firestore.dart';

/// users/{uid}.fcm_tokens: where the bridge finds this person's phones, and users/{uid}.lang:
/// the language of their pushes (en or ar).
class PushTokens {
  PushTokens(this._db, this.uid);

  static const _maxTokens = 10; // the limit in firestore.rules

  final FirebaseFirestore _db;
  final String uid;

  Future<void> save(String token, {String? language}) async {
    final ref = _db.doc('users/$uid');
    final current = (await ref.get()).data()?['fcm_tokens'] as List?;
    final tokens = List<String>.from(current ?? const [])
      ..remove(token)
      ..add(token);
    final kept = tokens.length > _maxTokens
        ? tokens.sublist(tokens.length - _maxTokens)
        : tokens;
    final doc = {'fcm_tokens': kept, 'updated_at': FieldValue.serverTimestamp()};
    if (language == null) return ref.set(doc, SetOptions(merge: true));
    try {
      await ref.set({...doc, 'lang': language}, SetOptions(merge: true));
    } on FirebaseException catch (e) {
      // Rules deployed before the language field: the token matters more, so it is saved alone
      // (pushes then stay in English until `firebase deploy --only firestore:rules`).
      if (e.code != 'permission-denied') rethrow;
      await ref.set(doc, SetOptions(merge: true));
    }
  }

  /// The farmer switched the app's language: their next pushes follow.
  Future<void> saveLanguage(String language) => _db
      .doc('users/$uid')
      .set({'lang': language, 'updated_at': FieldValue.serverTimestamp()}, SetOptions(merge: true));
}
