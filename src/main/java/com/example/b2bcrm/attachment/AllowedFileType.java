package com.example.b2bcrm.attachment;

import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Locale;
import java.util.Optional;
import java.util.function.Predicate;

/** 첨부할 수 있는 파일 형식. 확장자만 바꾼 파일을 막기 위해 내용의 특징도 확인한다. */
public enum AllowedFileType {
    PDF(content -> startsWith(content, "%PDF-")),
    CSV(AllowedFileType::isText),
    XLS(content -> isOldOffice(content, "Workbook") || isOldOffice(content, "Book")),
    XLSX(content -> isOffice(content, "xl/workbook.xml")),
    PPT(content -> isOldOffice(content, "PowerPoint Document")),
    PPTX(content -> isOffice(content, "ppt/presentation.xml")),
    JPG(content -> startsWith(content, "\u00ff\u00d8\u00ff")),
    JPEG(JPG.matcher),
    PNG(content -> startsWith(content, "\u0089PNG\r\n\u001a\n")),
    GIF(content -> startsWith(content, "GIF87a") || startsWith(content, "GIF89a")),
    WEBP(content -> startsWith(content, "RIFF") && content.length > 12
        && new String(content, 8, 4, StandardCharsets.ISO_8859_1).equals("WEBP"));

    private final Predicate<byte[]> matcher;

    AllowedFileType(Predicate<byte[]> matcher) {
        this.matcher = matcher;
    }

    /** 마지막 점 뒤의 확장자로 찾는다. */
    public static Optional<AllowedFileType> of(String fileName) {
        String extension = fileName.substring(fileName.lastIndexOf('.') + 1).toUpperCase(Locale.ROOT);
        return Arrays.stream(values()).filter(type -> type.name().equals(extension)).findFirst();
    }

    public boolean matches(byte[] content) {
        return matcher.test(content);
    }

    private static boolean startsWith(byte[] content, String signature) {
        byte[] expected = signature.getBytes(StandardCharsets.ISO_8859_1);
        return content.length >= expected.length
            && Arrays.equals(content, 0, expected.length, expected, 0, expected.length);
    }

    /** 실행 파일 같은 바이너리에는 0번 바이트가 들어 있다. */
    private static boolean isText(byte[] content) {
        for (byte value : content) {
            if (value == 0) {
                return false;
            }
        }
        return true;
    }

    /** xlsx와 pptx는 ZIP이고 안에 든 파일 이름은 압축되지 않는다. 매크로가 든 파일은 받지 않는다. */
    private static boolean isOffice(byte[] content, String mainPart) {
        return startsWith(content, "PK\u0003\u0004")
            && contains(content, mainPart, StandardCharsets.ISO_8859_1)
            && !contains(content, "vbaProject.bin", StandardCharsets.ISO_8859_1);
    }

    /** xls와 ppt는 OLE 파일이고 안에 든 스트림 이름이 UTF-16으로 적혀 있다. */
    private static boolean isOldOffice(byte[] content, String stream) {
        return startsWith(content, "\u00d0\u00cf\u0011\u00e0\u00a1\u00b1\u001a\u00e1")
            && contains(content, stream + "\0", StandardCharsets.UTF_16LE);
    }

    private static boolean contains(byte[] content, String text, Charset charset) {
        String bytes = new String(text.getBytes(charset), StandardCharsets.ISO_8859_1);
        return new String(content, StandardCharsets.ISO_8859_1).contains(bytes);
    }
}
