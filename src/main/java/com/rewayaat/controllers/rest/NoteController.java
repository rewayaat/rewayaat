package com.rewayaat.controllers.rest;

import com.rewayaat.core.data.UserAccount;
import com.rewayaat.core.data.UserNote;
import com.rewayaat.service.AuthService;
import com.rewayaat.service.NoteMarkdown;
import com.rewayaat.service.UiMessages;
import com.rewayaat.service.UserNoteService;
import io.swagger.v3.oas.annotations.Hidden;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.CookieValue;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * A signed-in reader's private notes.
 *
 * <p>Every answer is {@code no-store}, and unlike the collections API there is no
 * {@code @CrossOrigin} here: no other site has a reason to call this.
 */
@Hidden
@RestController
@RequestMapping(value = "/v1/notes", produces = MediaType.APPLICATION_JSON_VALUE)
public class NoteController {

    /** The address of the account the calling page was opened for, URL-encoded. */
    public static final String READER_HEADER = "X-Notes-Reader";

    private final AuthService auth;
    private final UserNoteService notes;
    private final NoteMarkdown markdown;
    private final UiMessages ui;

    public NoteController(AuthService auth, UserNoteService notes, NoteMarkdown markdown, UiMessages ui) {
        this.auth = auth;
        this.notes = notes;
        this.markdown = markdown;
        this.ui = ui;
    }

    record LookupRequest(List<String> hadithIds) {
    }

    record SaveRequest(String hadithId, String body, String version) {
    }

    record PreviewRequest(String body) {
    }

    record HighlightRequest(String hadithId, String quote, String prefix, String suffix, List<String> replaces) {
    }

    private static class RefusedException extends Exception {
        private final HttpStatus status;
        private final String messageKey;

        RefusedException(HttpStatus status, String messageKey) {
            super(messageKey);
            this.status = status;
            this.messageKey = messageKey;
        }
    }

    @ExceptionHandler(RefusedException.class)
    ResponseEntity<Map<String, Object>> handleRefused(RefusedException ex) {
        return refused(ex.status, ex.messageKey);
    }

    /**
     * Who is asking, provided the page knows it too. The cookie is shared by every tab, so a tab
     * left open by one reader would otherwise write into the account of whoever signed in since.
     */
    private UserAccount reader(String session, String page) throws Exception {
        UserAccount user = auth.authenticatedUser(session);
        if (user == null) {
            throw new RefusedException(HttpStatus.UNAUTHORIZED, "api.auth.required");
        }
        if (page == null || !user.getEmail().equals(URLDecoder.decode(page, StandardCharsets.UTF_8))) {
            throw new RefusedException(HttpStatus.FORBIDDEN, "api.note.otherAccount");
        }
        return user;
    }

    /** The reader's notes on the narrations of one page. A POST because a chapter can hold hundreds. */
    @PostMapping("/lookup")
    public ResponseEntity<Map<String, Object>> lookup(
            @CookieValue(value = AuthService.AUTH_COOKIE, required = false) String session,
            @RequestHeader(value = READER_HEADER, required = false) String page,
            @RequestBody LookupRequest request) throws Exception {
        UserAccount user = reader(session, page);
        List<String> ids = request.hadithIds() == null ? List.of() : request.hadithIds();
        return answer(HttpStatus.OK, Map.of("ok", true, "notes",
                notes.find(user.getEmail(), ids).stream().map(this::view).toList()));
    }

    @PutMapping
    public ResponseEntity<Map<String, Object>> save(
            @CookieValue(value = AuthService.AUTH_COOKIE, required = false) String session,
            @RequestHeader(value = READER_HEADER, required = false) String page,
            @RequestBody SaveRequest request) throws Exception {
        UserAccount user = reader(session, page);
        if (request.hadithId() == null || request.hadithId().isBlank()
                || request.body() == null || request.body().isBlank()) {
            return refused(HttpStatus.BAD_REQUEST, "api.note.empty");
        }
        if (request.body().length() > UserNoteService.MAX_BODY_CHARS) {
            return refused(HttpStatus.BAD_REQUEST, "api.note.tooLong");
        }
        try {
            UserNoteService.Stored saved = notes.save(user.getEmail(), request.hadithId(),
                    request.body(), request.version());
            if (saved == null) {
                return refused(HttpStatus.NOT_FOUND, "api.note.noHadith");
            }
            return answer(HttpStatus.OK, Map.of("ok", true, "note", view(saved)));
        } catch (UserNoteService.ConflictException ex) {
            return conflict(ex);
        }
    }

    @DeleteMapping
    public ResponseEntity<Map<String, Object>> delete(
            @CookieValue(value = AuthService.AUTH_COOKIE, required = false) String session,
            @RequestHeader(value = READER_HEADER, required = false) String page,
            @RequestParam("hadith_id") String hadithId, @RequestParam("version") String version) throws Exception {
        UserAccount user = reader(session, page);
        // Already gone is what the reader asked for, so it is not an error.
        try {
            return remaining(notes.deleteBody(user.getEmail(), hadithId, version));
        } catch (UserNoteService.ConflictException ex) {
            return conflict(ex);
        }
    }

    @PostMapping("/highlights")
    public ResponseEntity<Map<String, Object>> highlight(
            @CookieValue(value = AuthService.AUTH_COOKIE, required = false) String session,
            @RequestHeader(value = READER_HEADER, required = false) String page,
            @RequestBody HighlightRequest request) throws Exception {
        UserAccount user = reader(session, page);
        if (request.hadithId() == null || request.hadithId().isBlank()
                || request.quote() == null || request.quote().isBlank()) {
            return refused(HttpStatus.BAD_REQUEST, "api.note.empty");
        }
        UserNote.Highlight added = new UserNote.Highlight(UUID.randomUUID().toString(), request.quote(),
                context(request.prefix()), context(request.suffix()));
        try {
            UserNoteService.Stored saved = notes.highlight(user.getEmail(), request.hadithId(), added,
                    request.replaces() == null ? List.of() : request.replaces());
            return saved == null ? refused(HttpStatus.NOT_FOUND, "api.note.noHadith") : remaining(saved);
        } catch (IllegalArgumentException ex) {
            return refused(HttpStatus.BAD_REQUEST, "api.note.tooManyHighlights");
        }
    }

    @DeleteMapping("/highlights")
    public ResponseEntity<Map<String, Object>> removeHighlight(
            @CookieValue(value = AuthService.AUTH_COOKIE, required = false) String session,
            @RequestHeader(value = READER_HEADER, required = false) String page,
            @RequestParam("hadith_id") String hadithId, @RequestParam("id") String id) throws Exception {
        UserAccount user = reader(session, page);
        return remaining(notes.removeHighlight(user.getEmail(), hadithId, id));
    }

    private static String context(String text) {
        return text == null ? "" : text.substring(0, Math.min(text.length(), 64));
    }

    /** What the reader has on the narration now, which may be nothing. */
    private ResponseEntity<Map<String, Object>> remaining(UserNoteService.Stored stored) {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("ok", true);
        payload.put("note", stored == null ? null : view(stored));
        return answer(HttpStatus.OK, payload);
    }

    @PostMapping("/preview")
    public ResponseEntity<Map<String, Object>> preview(
            @CookieValue(value = AuthService.AUTH_COOKIE, required = false) String session,
            @RequestHeader(value = READER_HEADER, required = false) String page,
            @RequestBody PreviewRequest request) throws Exception {
        reader(session, page);
        if (request.body() != null && request.body().length() > UserNoteService.MAX_BODY_CHARS) {
            return refused(HttpStatus.BAD_REQUEST, "api.note.tooLong");
        }
        return answer(HttpStatus.OK, Map.of("ok", true, "html", markdown.toHtml(request.body())));
    }

    private Map<String, Object> view(UserNoteService.Stored stored) {
        Map<String, Object> view = new LinkedHashMap<>();
        view.put("hadithId", stored.note().hadithId());
        view.put("body", stored.note().body());
        view.put("html", markdown.toHtml(stored.note().body()));
        view.put("highlights", stored.note().highlights());
        view.put("version", stored.version());
        view.put("updatedAt", stored.note().updatedAt());
        return view;
    }

    private ResponseEntity<Map<String, Object>> conflict(UserNoteService.ConflictException ex) {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("ok", false);
        payload.put("message", ui.say("api.note.conflict"));
        payload.put("current", ex.current() == null ? null : view(ex.current()));
        return answer(HttpStatus.CONFLICT, payload);
    }

    private ResponseEntity<Map<String, Object>> refused(HttpStatus status, String messageKey) {
        return answer(status, Map.of("ok", false, "message", ui.say(messageKey)));
    }

    private static ResponseEntity<Map<String, Object>> answer(HttpStatus status, Map<String, Object> payload) {
        return ResponseEntity.status(status).cacheControl(CacheControl.noStore()).body(payload);
    }
}
