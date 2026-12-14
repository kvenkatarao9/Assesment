import unittest
from concurrent.futures import ThreadPoolExecutor
from cources import CourseWaitlistService


class TestCourseWaitlist(unittest.TestCase):
    def setUp(self):
        self.service = CourseWaitlistService("CS-101", capacity=2, prerequisites=["INTRO-CS"])

    def test_enroll_and_prereq_check(self):
        bad = self.service.enroll("S1", [])
        self.assertEqual(bad["status"], "INELIGIBLE")

        good = self.service.enroll("S1", ["INTRO-CS"])
        self.assertEqual(good["status"], "ENROLLED")
        self.assertEqual(self.service.get_state()["enrolled"], ["S1"])

    def test_waitlist_and_duplicates(self):
        self.service.enroll("S1", ["INTRO-CS"])
        self.service.enroll("S2", ["INTRO-CS"])

        # Duplicate enrollment
        self.assertEqual(self.service.enroll("S1", ["INTRO-CS"])["status"], "ALREADY_ENROLLED")

        # Full capacity -> waitlist
        w1 = self.service.enroll("S3", ["INTRO-CS"])
        self.assertEqual(w1["status"], "WAITLISTED")

        # Duplicate waitlist
        self.assertEqual(self.service.enroll("S3", ["INTRO-CS"])["status"], "ALREADY_WAITLISTED")

    def test_fifo_promotion_and_skip_ineligible(self):
        self.service.enroll("S1", ["INTRO-CS"])
        self.service.enroll("S2", ["INTRO-CS"])
        self.service.enroll("S3", ["INTRO-CS"])
        self.service.enroll("S4", ["INTRO-CS"])

        # Suppose S3 lost prerequisite eligibility while waiting
        self.service.learner_records["S3"] = set()

        result = self.service.drop("S1")
        self.assertEqual(result["status"], "DROPPED_AND_PROMOTED")
        self.assertEqual(result["promoted_id"], "S4")
        self.assertEqual(self.service.get_state()["enrolled"], ["S2", "S4"])
        self.assertEqual(self.service.get_state()["waitlist"], [])

    def test_invalid_and_duplicate_drops(self):
        self.service.enroll("S1", ["INTRO-CS"])
        self.assertEqual(self.service.drop("")["status"], "INVALID")
        self.assertEqual(self.service.drop("UNKNOWN")["status"], "NOT_FOUND")

        self.assertEqual(self.service.drop("S1")["status"], "DROPPED")
        # Dropping a second time should cleanly return NOT_FOUND
        self.assertEqual(self.service.drop("S1")["status"], "NOT_FOUND")

    def test_concurrent_enrollments(self):
        service = CourseWaitlistService("CS-202", capacity=3, prerequisites=["INTRO-CS"])
        student_ids = [f"S{i}" for i in range(15)]

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda sid: service.enroll(sid, ["INTRO-CS"]), student_ids))

        enrolled = [r for r in results if r["status"] == "ENROLLED"]
        waitlisted = [r for r in results if r["status"] == "WAITLISTED"]

        self.assertEqual(len(enrolled), 3)
        self.assertEqual(len(waitlisted), 12)
        self.assertEqual(len(service.get_state()["enrolled"]), 3)


if __name__ == "__main__":
    unittest.main()