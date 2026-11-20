import 'package:fake_cloud_firestore/fake_cloud_firestore.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:spg_guardian/services/push_tokens.dart';

void main() {
  late FakeFirebaseFirestore db;
  late PushTokens tokens;

  setUp(() {
    db = FakeFirebaseFirestore();
    tokens = PushTokens(db, 'u1');
  });

  Future<List<Object?>> stored() async =>
      (await db.doc('users/u1').get()).data()!['fcm_tokens'] as List<Object?>;

  test('stores a token with only the fields the rules allow', () async {
    await tokens.save('a');
    final d = (await db.doc('users/u1').get()).data()!;
    expect(d.keys.toSet(), {'fcm_tokens', 'updated_at'});
    expect(d['fcm_tokens'], ['a']);
  });

  test('the same token is not stored twice', () async {
    await tokens.save('a');
    await tokens.save('a');
    expect(await stored(), ['a']);
  });

  test('keeps the 10 newest tokens, the limit in the rules', () async {
    for (var i = 0; i < 12; i++) {
      await tokens.save('t$i');
    }
    final list = await stored();
    expect(list, hasLength(10));
    expect(list.first, 't2');
    expect(list.last, 't11');
  });

  test('the push language goes with the token, and follows a later switch', () async {
    await tokens.save('a', language: 'ar');
    var d = (await db.doc('users/u1').get()).data()!;
    expect(d.keys.toSet(), {'fcm_tokens', 'updated_at', 'lang'});
    expect(d['lang'], 'ar');
    await tokens.saveLanguage('en');
    d = (await db.doc('users/u1').get()).data()!;
    expect(d['lang'], 'en');
    expect(d['fcm_tokens'], ['a']);             // the switch keeps the phone's token
  });
}
