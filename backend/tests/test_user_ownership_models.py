import unittest

from backend.models import (
    Conversation,
    Document,
    DocumentChunk,
    Message,
    User,
)


class UserOwnershipModelTests(unittest.TestCase):
    def test_owner_fields_are_nullable_for_existing_rows(self):
        self.assertTrue(Conversation.__table__.c.user_id.nullable)
        self.assertTrue(Document.__table__.c.user_id.nullable)

    def test_children_inherit_ownership_through_their_parent(self):
        self.assertNotIn("user_id", Message.__table__.c)
        self.assertNotIn("user_id", DocumentChunk.__table__.c)
        conversation_targets = {
            foreign_key.target_fullname
            for foreign_key in Conversation.__table__.c.user_id.foreign_keys
        }
        document_targets = {
            foreign_key.target_fullname
            for foreign_key in Document.__table__.c.user_id.foreign_keys
        }
        self.assertEqual(conversation_targets, {"users.id"})
        self.assertEqual(document_targets, {"users.id"})
        self.assertEqual(User.__tablename__, "users")
        self.assertEqual(DocumentChunk.__table__.c.embedding.type.dim, 768)


if __name__ == "__main__":
    unittest.main()
