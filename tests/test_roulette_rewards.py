"""Exercise Firebase's actual transaction retry loop with deterministic ETag conflicts."""
import unittest
from functools import partial
from unittest.mock import Mock

from firebase_admin.db import Reference

from database import DBhandler


class RewardTransactionTests(unittest.TestCase):
    def setUp(self):
        self.db = DBhandler.__new__(DBhandler)
        self.db.db = Mock(spec=Reference)
        self.user = self.db.db.child.return_value.child.return_value

    def simulate_conflicts(self, ref, initial, *newer_snapshots):
        snapshots = iter(newer_snapshots)
        ref.get.return_value = initial, "initial-etag"
        ref.transaction.side_effect = partial(Reference.transaction, ref)

        def compare_and_set(expected_etag, candidate):
            self.assertIsNotNone(candidate)  # Firebase rejects null transaction writes.
            try:
                return False, next(snapshots), "new-etag"
            except StopIteration:
                return True, candidate, "saved-etag"

        ref.set_if_unchanged.side_effect = compare_and_set

    def test_signup_race_preserves_existing_account_and_balance(self):
        self.simulate_conflicts(self.user, None, {"pw": "winner", "roulette_tickets": 2})
        self.assertFalse(self.db.insert_user("member", "other", "a@example.com", ""))
        self.assertEqual(self.user.set_if_unchanged.call_count, 1)
        candidate = self.user.set_if_unchanged.call_args.args[1]
        self.assertEqual(candidate["roulette_tickets"], 3)
        self.assertIs(candidate["signup_gift_pending"], True)

    def test_concurrent_logins_cannot_both_claim_the_banner(self):
        pending = self.user.child.return_value
        self.simulate_conflicts(pending, True, False)
        self.assertFalse(self.db.claim_signup_gift("member"))
        self.assertEqual(pending.set_if_unchanged.call_count, 1)

    def test_last_ticket_spent_by_another_tab_cancels_draw(self):
        self.simulate_conflicts(self.user, {"roulette_tickets": 1}, {"roulette_tickets": 0})
        self.assertIsNone(self.db.draw("member", "cushion"))
        self.assertEqual(self.user.set_if_unchanged.call_count, 1)

    def test_duplicate_win_uses_committed_balance_and_keeps_other_fields(self):
        current = {"roulette_tickets": 2, "room_items": {"tulip": True}, "email": "member@example.com"}
        self.simulate_conflicts(self.user, {"roulette_tickets": 3}, current)
        self.assertEqual(self.db.draw("member", "tulip"), (1, True))
        self.assertEqual(self.user.set_if_unchanged.call_args.args[1], {**current, "roulette_tickets": 1})

    def test_placement_retry_preserves_concurrently_placed_item(self):
        user = {"room_items": {"tulip": True, "window": True}}
        self.simulate_conflicts(self.user, user, {**user, "room_equipped": {"window": True}})
        state = self.db.set_room_placement("member", "tulip", True)
        self.assertEqual(state, {"owned": ["tulip", "window"], "equipped": ["tulip", "window"]})
