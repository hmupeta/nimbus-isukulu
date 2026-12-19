
package com.schoolerp.academics;

import java.time.Instant;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Three-stage secondary school results workflow:
 *
 *   1. SUBJECT TEACHER enters scores for their subject -> submits -> SUBMITTED_TO_CLASS_TEACHER
 *   2. CLASS TEACHER compiles the whole class's gradebook across all subjects,
 *      can still edit for completeness/consistency -> compiles -> COMPILED
 *   3. HEADMASTER gives final approval -> APPROVED -> released, parents can see it
 *
 * Either reviewer can send it back a step instead of moving it forward.
 * Parents and report cards only ever read APPROVED rows.
 */
@Service
public class ResultApprovalService {

    private final SubjectResultRepository resultRepository;
    private final SubjectResultAuditRepository auditRepository;
    private final WhatsAppNotifier whatsAppNotifier;

    public ResultApprovalService(SubjectResultRepository resultRepository,
                                  SubjectResultAuditRepository auditRepository,
                                  WhatsAppNotifier whatsAppNotifier) {
        this.resultRepository = resultRepository;
        this.auditRepository = auditRepository;
        this.whatsAppNotifier = whatsAppNotifier;
    }

    // ---- Stage 1: subject teacher ----

    /** Subject teacher edits a score. Only allowed while DRAFT or returned to them. */
    @Transactional
    public SubjectResult saveDraft(UUID resultId, double score, String comment, UUID teacherId) {
        SubjectResult result = resultRepository.getForTeacherEdit(resultId, teacherId);
        if (!(result.getStatus() == ResultStatus.DRAFT
                || result.getStatus() == ResultStatus.RETURNED_BY_CLASS_TEACHER
                || result.getStatus() == ResultStatus.RETURNED_BY_HEADMASTER)) {
            throw new IllegalStateException("Cannot edit a result at status " + result.getStatus());
        }
        result.setScore(score);
        result.setTeacherComment(comment);
        return resultRepository.save(result);
    }

    /** Subject teacher submits their subject's results for the class teacher to compile. */
    @Transactional
    public void submitToClassTeacher(UUID classId, UUID subjectId, UUID termId, UUID teacherId) {
        var results = resultRepository.findByClassSubjectTerm(classId, subjectId, termId);
        for (SubjectResult r : results) {
            transition(r, ResultStatus.SUBMITTED_TO_CLASS_TEACHER, teacherId, null);
        }
    }

    // ---- Stage 2: class teacher ----

    /** Class teacher can still adjust a score while compiling, before passing it on. */
    @Transactional
    public SubjectResult adjustAsClassTeacher(UUID resultId, double score, UUID classTeacherId) {
        SubjectResult result = resultRepository.getById(resultId);
        requireStatus(result, ResultStatus.SUBMITTED_TO_CLASS_TEACHER);
        result.setScore(score);
        return resultRepository.save(result);
    }

    /** Class teacher has checked the whole class's gradebook and compiles it for the headmaster. */
    @Transactional
    public void compile(UUID classId, UUID termId, UUID classTeacherId) {
        var results = resultRepository.findByClassTerm(classId, termId); // across ALL subjects
        for (SubjectResult r : results) {
            if (r.getStatus() == ResultStatus.SUBMITTED_TO_CLASS_TEACHER) {
                transition(r, ResultStatus.COMPILED, classTeacherId, null);
            }
        }
    }

    /** Class teacher sends one subject's results back to the subject teacher. */
    @Transactional
    public void returnToSubjectTeacher(UUID resultId, UUID classTeacherId, String reason) {
        SubjectResult result = resultRepository.getById(resultId);
        requireStatus(result, ResultStatus.SUBMITTED_TO_CLASS_TEACHER);
        result.setRejectionReason(reason);
        transition(result, ResultStatus.RETURNED_BY_CLASS_TEACHER, classTeacherId, reason);
    }

    // ---- Stage 3: headmaster ----

    /** Headmaster gives final approval for the whole class/term - this is what releases results. */
    @Transactional
    public void approveAndRelease(UUID classId, UUID termId, UUID headmasterId) {
        var results = resultRepository.findByClassTerm(classId, termId);
        for (SubjectResult r : results) {
            if (r.getStatus() == ResultStatus.COMPILED) {
                transition(r, ResultStatus.APPROVED, headmasterId, null);
            }
        }
        whatsAppNotifier.sendResultsPublishedForClass(classId, termId);
    }

    /** Headmaster sends the whole compiled gradebook back to the class teacher. */
    @Transactional
    public void returnToClassTeacher(UUID classId, UUID termId, UUID headmasterId, String reason) {
        var results = resultRepository.findByClassTerm(classId, termId);
        for (SubjectResult r : results) {
            if (r.getStatus() == ResultStatus.COMPILED) {
                r.setRejectionReason(reason);
                transition(r, ResultStatus.RETURNED_BY_HEADMASTER, headmasterId, reason);
            }
        }
    }

    private void requireStatus(SubjectResult result, ResultStatus expected) {
        if (result.getStatus() != expected) {
            throw new IllegalStateException("Expected status " + expected + " but was " + result.getStatus());
        }
    }

    private void transition(SubjectResult result, ResultStatus newStatus, UUID actorId, String note) {
        ResultStatus from = result.getStatus();
        result.setStatus(newStatus);
        Instant now = Instant.now();
        if (newStatus == ResultStatus.SUBMITTED_TO_CLASS_TEACHER) result.setSubmittedAt(now);
        if (newStatus == ResultStatus.COMPILED || newStatus == ResultStatus.RETURNED_BY_CLASS_TEACHER) {
            result.setCompiledBy(actorId);
            result.setCompiledAt(now);
        }
        if (newStatus == ResultStatus.APPROVED || newStatus == ResultStatus.RETURNED_BY_HEADMASTER) {
            result.setApprovedBy(actorId);
            result.setApprovedAt(now);
        }
        resultRepository.save(result);
        auditRepository.record(result.getId(), from, newStatus, actorId, note);
    }

    public enum ResultStatus {
        DRAFT,
        SUBMITTED_TO_CLASS_TEACHER,
        RETURNED_BY_CLASS_TEACHER,
        COMPILED,
        RETURNED_BY_HEADMASTER,
        APPROVED
    }
}
