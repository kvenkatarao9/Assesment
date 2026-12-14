import threading


class CourseWaitlistService:
    def __init__(self, course_id, capacity, prerequisites=None):
        if not course_id or capacity < 1:
            raise ValueError("Invalid course_id or capacity")

        self.course_id = course_id
        self.capacity = capacity
        self.prerequisites = set(prerequisites or [])

        self.enrolled = set()
        self.waitlist = []  # Plain list used as a FIFO queue (append / pop(0))
        self.learner_records = {}
        self.lock = threading.Lock()

    def has_prerequisites(self, completed_courses):
        return self.prerequisites.issubset(set(completed_courses))

    def enroll(self, learner_id, completed_courses):
        if not learner_id or not str(learner_id).strip():
            return {"status": "INVALID", "message": "Learner ID is required"}

        with self.lock:
            # Keep latest completed courses in case eligibility changes while waiting
            self.learner_records[learner_id] = set(completed_courses)

            if learner_id in self.enrolled:
                return {"status": "ALREADY_ENROLLED", "message": f"{learner_id} is already enrolled"}

            if learner_id in self.waitlist:
                return {"status": "ALREADY_WAITLISTED", "message": f"{learner_id} is already on the waitlist"}

            if not self.has_prerequisites(completed_courses):
                return {"status": "INELIGIBLE", "message": f"{learner_id} does not meet prerequisites"}

            if len(self.enrolled) < self.capacity:
                self.enrolled.add(learner_id)
                return {"status": "ENROLLED", "message": f"{learner_id} enrolled successfully"}

            self.waitlist.append(learner_id)
            return {
                "status": "WAITLISTED",
                "message": f"Course full. {learner_id} added to waitlist (position {len(self.waitlist)})",
            }

    def drop(self, learner_id):
        if not learner_id or not str(learner_id).strip():
            return {"status": "INVALID", "message": "Learner ID is required"}

        with self.lock:
            if learner_id in self.waitlist:
                self.waitlist.remove(learner_id)
                return {"status": "REMOVED_FROM_WAITLIST", "message": f"{learner_id} removed from waitlist"}

            if learner_id not in self.enrolled:
                return {"status": "NOT_FOUND", "message": f"{learner_id} is not enrolled or waitlisted"}

            self.enrolled.remove(learner_id)
            promoted = self._promote_from_waitlist()

            if promoted:
                return {
                    "status": "DROPPED_AND_PROMOTED",
                    "promoted_id": promoted,
                    "message": f"{learner_id} dropped; {promoted} promoted from waitlist",
                }

            return {"status": "DROPPED", "message": f"{learner_id} dropped; no eligible learner promoted"}

    def _promote_from_waitlist(self):
        # Loop until we find an eligible learner or the waitlist is empty.
        # Anyone who became ineligible while waiting is skipped and dropped from the queue.
        while self.waitlist and len(self.enrolled) < self.capacity:
            next_id = self.waitlist.pop(0)
            completed = self.learner_records.get(next_id, set())

            if self.has_prerequisites(completed):
                self.enrolled.add(next_id)
                return next_id

        return None

    def get_state(self):
        with self.lock:
            return {
                "course_id": self.course_id,
                "capacity": self.capacity,
                "enrolled": sorted(self.enrolled),
                "waitlist": list(self.waitlist),
            }