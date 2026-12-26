package com.example.b2bcrm.attachment;

import java.io.IOException;
import java.util.List;
import com.example.b2bcrm.deal.Deal;
import com.example.b2bcrm.deal.DealService;
import com.example.b2bcrm.user.AppUser;
import com.example.b2bcrm.user.UserService;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

/** 올리기와 지우기는 Deal을 수정할 수 있는 사람만, 받기는 로그인한 사용자라면 누구나 할 수 있다. */
@Service
public class AttachmentService {

    private final AttachmentRepository attachmentRepository;
    private final DealService dealService;
    private final UserService userService;

    public AttachmentService(
        AttachmentRepository attachmentRepository,
        DealService dealService,
        UserService userService
    ) {
        this.attachmentRepository = attachmentRepository;
        this.dealService = dealService;
        this.userService = userService;
    }

    public List<AttachmentResponse> findAttachments(Long dealId) {
        return attachmentRepository.findSummaries(dealId);
    }

    public AttachmentResponse upload(Long dealId, MultipartFile file, String username, String password)
        throws IOException {
        AppUser actor = userService.authenticate(username, password);
        Deal deal = dealService.getEditableDeal(dealId, actor);
        String fileName = cleanName(file.getOriginalFilename());
        byte[] content = file.getBytes();
        requireAllowed(fileName, content);
        return AttachmentResponse.from(
            attachmentRepository.save(new Attachment(deal, fileName, content, actor.getUsername())));
    }

    public Attachment download(Long id, AttachmentActorRequest request) {
        userService.authenticate(request.username(), request.password());
        return getAttachment(id);
    }

    @Transactional
    public void delete(Long id, AttachmentActorRequest request) {
        AppUser actor = userService.authenticate(request.username(), request.password());
        Attachment attachment = getAttachment(id);
        dealService.getEditableDeal(attachment.getDeal().getId(), actor);
        attachmentRepository.delete(attachment);
    }

    /** 브라우저가 보낸 경로와 줄바꿈 같은 제어 문자를 뺀다. */
    private String cleanName(String original) {
        String name = original == null ? "" : original;
        name = name.substring(Math.max(name.lastIndexOf('/'), name.lastIndexOf('\\')) + 1);
        return name.replaceAll("\\p{Cntrl}", "").trim();
    }

    private void requireAllowed(String fileName, byte[] content) {
        if (fileName.length() > Attachment.MAX_NAME_LENGTH) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "File name is too long.");
        }
        AllowedFileType type = AllowedFileType.of(fileName).orElseThrow(() -> new ResponseStatusException(
            HttpStatus.UNSUPPORTED_MEDIA_TYPE, "Only PDF, CSV, Excel, PowerPoint, and image files can be uploaded."));
        if (content.length == 0) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "The file is empty.");
        }
        if (!type.matches(content)) {
            throw new ResponseStatusException(
                HttpStatus.UNSUPPORTED_MEDIA_TYPE, "The file content does not match its " + type + " extension.");
        }
    }

    private Attachment getAttachment(Long id) {
        return attachmentRepository.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "File not found."));
    }
}
