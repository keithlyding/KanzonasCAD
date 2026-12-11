"""Two fixes from the owner, Dec 10 2026:
- "When I copy and paste a tb, it doesn't automatically give me a terminal number": a copied
  terminal of a strip known by its tag alone (TB902, no Terminal strip symbol so tagged) was
  left with no number; it takes the strip's lowest free numbers now, in the sheet's numbering
  order (tags._number_by_tag), as a terminal linked to a Terminal strip always did.
- "This is asking me to pick CR1601 each time, and it's already taken. It needs to ask me the
  nearest untaken option": a contact placed offers first the nearest device with no contact
  of its kind yet (tags.candidates' contact), and says so."""
import unittest

from tests.util import APP, window, type_in

from kanzonascad import commands as C
from kanzonascad import model as M


class Base(unittest.TestCase):
    def setUp(self):
        self.win, self.v = window()
        v = self.v
        v.osnap_on = v.snap_on = v.ortho_on = v.polar_on = False
        self.p = v.project
        self.lib = self.win.library

    def tearDown(self):
        self.p.saved_at = len(self.p.undo_stack)
        self.win.close()
        self.assertTrue(APP)

    def insert(self, name, at, *typed):
        s = self.v.sheet()
        before = set(s.entities)
        self.v.run(C.InsertCmd, self.lib.get("symbol", name), {})
        type_in(self.v, "%r,%r" % at)
        for t in typed:
            type_in(self.v, t)
        return [e for i, e in s.entities.items() if i not in before and isinstance(e, M.Insert)]


class TerminalPasteTest(Base):
    def term(self, at, tag, num):
        d = self.lib.get("symbol", "Terminal")
        with self.p.edit("terminal") as ed:
            if d.name not in self.p.blocks:
                ed.block(d)
            return ed.add(self.v.sheet(), M.Insert(d.name, at, defn=self.p.blocks[d.name],
                                                   attrs={"TAG": tag, "TERM": num}))

    def terminals(self):
        return sorted(((e.attrs.get("TAG"), e.attrs.get("TERM")) for e in self.v.sheet().inserts()
                       if e.block == "Terminal"), key=lambda t: (t[0], int(t[1] or 0)))

    def test_pasted_terminals_take_the_next_free_numbers(self):
        a = self.term((3.0, 9.0), "TB5", "1")
        b = self.term((3.0, 8.0), "TB5", "2")
        self.term((3.0, 7.0), "TB5", "4")
        self.assertEqual([t for t in self.terminals()],
                         [("TB5", "1"), ("TB5", "2"), ("TB5", "4")])
        self.v.set_selection({a.id, b.id})
        self.assertTrue(self.win.copy_clip())
        self.win.paste()
        bx, by = self.v.cmd.base_pt          # (where it was copied from: 6" to the right)
        type_in(self.v, "%r,%r" % (bx + 6.0, by))
        # (the gap first, then past the last, top to bottom)
        self.assertEqual(self.terminals(), [("TB5", "1"), ("TB5", "2"), ("TB5", "3"),
                                            ("TB5", "4"), ("TB5", "5")])
        got = {e.pos[1]: e.attrs["TERM"] for e in self.v.sheet().inserts()
               if e.block == "Terminal" and e.pos[0] > 8.0}
        self.assertEqual(got, {9.0: "3", 8.0: "5"})
        self.win.undo()
        self.assertEqual(len(self.terminals()), 3)

    def test_the_copy_command_too(self):
        a = self.term((3.0, 9.0), "TB6", "7")
        self.v.set_selection({a.id})
        self.v.run(C.CopyCmd)
        type_in(self.v, "3,9")
        type_in(self.v, "6,9")
        self.v.cancel()
        self.assertEqual(self.terminals(), [("TB6", "1"), ("TB6", "7")])


class NearestFreeContactTest(Base):
    def test_the_nearest_device_with_no_contact_of_its_kind(self):
        coils = [self.insert("Relay coil", (3.0, 9.0 - i))[0] for i in range(3)]
        tags = [c.attrs["TAG"] for c in coils]
        self.insert("Contact NO", (12.0, 9.0), tags[0])
        # (placed level with the first coil, which is the nearest: it has its NO contact, so
        # the nearest without one is offered)
        self.v.run(C.InsertCmd, self.lib.get("symbol", "Contact NO"), {})
        type_in(self.v, "12,9.2")
        self.assertIn((tags[1] + " (nearest)", tags[1]), self.v._prompt[1])
        self.assertIn("the nearest with no NO contact yet", self.v._prompt[0])
        type_in(self.v, tags[1])
        # (an NC contact there: the first coil has none yet)
        self.v.run(C.InsertCmd, self.lib.get("symbol", "Contact NC"), {})
        type_in(self.v, "12,9.4")
        self.assertIn((tags[0] + " (nearest)", tags[0]), self.v._prompt[1])
        self.v.cancel()

    def test_all_taken_the_nearest_as_before(self):
        (coil,) = self.insert("Relay coil", (3.0, 9.0))
        tag = coil.attrs["TAG"]
        self.insert("Contact NO", (12.0, 9.0), tag)
        self.v.run(C.InsertCmd, self.lib.get("symbol", "Contact NO"), {})
        type_in(self.v, "12,8")
        self.assertIn((tag + " (nearest)", tag), self.v._prompt[1])
        self.assertNotIn("no NO contact yet", self.v._prompt[0])
        self.v.cancel()


class TerminalAskedBeforeTheStepTest(unittest.TestCase):
    """A terminal number its strip already holds, typed in the Properties panel: asked before
    the step starts, not from inside it (the owner, Dec 10 2026: the program closed on him
    twice, typing a used number there and choosing the next free one; a box waiting for an
    answer with a step half done)."""

    def setUp(self):
        from tests.test_025_properties_panel import Base
        self.b = Base(methodName="run")
        self.b.setUp()
        self.p = self.b.p
        self.asked = []
        self.answer = "free"

        def ask(name, where, free):
            self.asked.append((name, free, self.p._edits_open))
            return self.answer
        self.b.win.ask_terminal_taken = ask
        self.one = self.b.add(self.b.term, (5, 5), attrs={"TAG": "TB1", "TERM": "1"})
        self.two = self.b.add(self.b.term, (8, 5), attrs={"TAG": "TB1", "TERM": "3"})
        self.b.win.properties()
        self.b.select(self.two)

    def tearDown(self):
        self.b.tearDown()

    def test_the_next_free_number(self):
        self.b.type("attr_TERM", "1")
        self.assertEqual(self.asked, [("TB1-1", "2", 0)])
        self.assertEqual(self.b.s.entities[self.two.id].attrs["TERM"], "2")

    def test_kept_as_typed_asked_once(self):
        self.answer = "keep"
        self.b.type("attr_TERM", "1")
        self.assertEqual(self.asked, [("TB1-1", "2", 0)])
        self.assertEqual(self.b.s.entities[self.two.id].attrs["TERM"], "1")

    def test_never_asked_inside_a_step(self):
        # (0.36.10, the battery, seed 9507, step 406: an attribute set on several terminal
        # footprints at once, one's tag written TB908-2 with 2 used, asked from inside the
        # step; now kept as written and said, never a box waiting with a step half done)
        from kanzonascad.props_panel import apply_changes
        win, s = self.b.win, self.b.s
        said = []
        win._say = lambda text, ms=0: said.append(text)
        with self.p.edit("an attribute") as ed:
            cur = s.entities[self.two.id]
            got = win.attribute_changes(self.p, s, cur, dict(cur.attrs, TERM="1"), {})
            apply_changes(ed, got)
        self.assertEqual(self.asked, [])
        self.assertTrue(any("TB1-1 is already used" in t and "kept" in t for t in said), said)

    def test_cancelled_nothing_changed(self):
        self.answer = None
        n = len(self.p.undo_stack)
        self.b.type("attr_TERM", "1")
        self.assertEqual(len(self.p.undo_stack), n)
        self.assertEqual(self.b.s.entities[self.two.id].attrs["TERM"], "3")
