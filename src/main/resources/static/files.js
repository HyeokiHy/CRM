// Deal에 파일을 첨부하는 화면. app.js와 quotes.js의 함수를 함께 쓴다.
const fileTranslations = {
  en: {
    files: "Files",
    filesFor: (company) => `${company} files`,
    chooseFile: "File to upload",
    fileHint: "PDF, CSV, Excel, PowerPoint, and image files up to 10 MB",
    fileTooLarge: "Files can be up to 10 MB.",
    upload: "Upload",
    download: "Download",
    deleteFile: "Delete",
    noFiles: "No files yet",
  },
  ko: {
    files: "파일",
    filesFor: (company) => `${company} 파일`,
    chooseFile: "올릴 파일",
    fileHint: "PDF, CSV, 엑셀, 파워포인트, 이미지 파일을 10MB까지 올릴 수 있습니다",
    fileTooLarge: "파일은 10MB까지 올릴 수 있습니다.",
    upload: "올리기",
    download: "받기",
    deleteFile: "삭제",
    noFiles: "아직 파일이 없습니다",
  },
  ja: {
    files: "ファイル",
    filesFor: (company) => `${company} のファイル`,
    chooseFile: "アップロードするファイル",
    fileHint: "PDF、CSV、Excel、PowerPoint、画像ファイルを10MBまでアップロードできます",
    fileTooLarge: "ファイルは10MBまでです。",
    upload: "アップロード",
    download: "ダウンロード",
    deleteFile: "削除",
    noFiles: "ファイルはまだありません",
  },
};
Object.entries(fileTranslations).forEach(([language, texts]) => Object.assign(translations[language], texts));
applyLanguage();

const MAX_FILE_BYTES = 10 * 1024 * 1024;
const fileDialog = document.querySelector("#fileDialog");
const fileForm = document.querySelector("#fileForm");
const fileInput = document.querySelector("#fileInput");
const fileList = document.querySelector("#fileList");
const fileError = document.querySelector("#fileError");
let fileDeal = null;

// 처리 중에는 버튼을 막고, 실패하면 파일 창 안에 이유를 보여준다.
async function runFileAction(button, action) {
  fileError.hidden = true;
  if (button) button.disabled = true;
  try {
    await action();
  } catch (error) {
    fileError.textContent = error.message;
    fileError.hidden = false;
  } finally {
    if (button) button.disabled = false;
  }
}

function openFiles(deal) {
  fileDeal = deal;
  document.querySelector("#fileDialogTitle").textContent = t("filesFor")(deal.company);
  fileForm.reset();
  fileList.replaceChildren();
  fileDialog.showModal();
  runFileAction(null, loadFiles);
}

async function loadFiles() {
  const deal = fileDeal;
  const files = await request(`/api/deals/${deal.id}/attachments`);
  if (deal !== fileDeal) return;
  fileList.replaceChildren(...(files.length ? files.map(renderFile) : [make("div", "empty", t("noFiles"))]));
}

function renderFile(file) {
  const row = make("article", "file-row");
  const info = make("div");
  info.append(make("strong", "", file.fileName), make("p", "", [
    formatFileSize(file.sizeBytes), file.uploadedBy, formatDate(new Date(file.uploadedAt)),
  ].join(" · ")));

  const download = make("button", "ghost", t("download"));
  download.type = "button";
  download.addEventListener("click", () => runFileAction(download, () => downloadFile(file)));
  const remove = make("button", "ghost", t("deleteFile"));
  remove.type = "button";
  remove.addEventListener("click", () => runFileAction(remove, async () => {
    await request(`/api/attachments/${file.id}`, { method: "DELETE", body: JSON.stringify(credentials()) });
    await loadFiles();
  }));
  row.append(info, download, remove);
  return row;
}

function formatFileSize(bytes) {
  return bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

async function downloadFile(file) {
  const response = await send(`/api/attachments/${file.id}/download`, {
    method: "POST",
    body: JSON.stringify(credentials()),
  });
  const url = URL.createObjectURL(await response.blob());
  const link = make("a");
  link.href = url;
  link.download = file.fileName;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

fileForm.addEventListener("submit", (event) => {
  event.preventDefault();
  runFileAction(fileForm.querySelector("button"), async () => {
    const file = fileInput.files[0];
    if (file.size > MAX_FILE_BYTES) throw new Error(t("fileTooLarge"));
    const body = new FormData();
    Object.entries(credentials()).forEach(([name, value]) => body.append(name, value));
    body.append("file", file);
    await request(`/api/deals/${fileDeal.id}/attachments`, { method: "POST", body });
    fileForm.reset();
    await loadFiles();
  });
});
document.querySelector("#closeFileDialogButton").addEventListener("click", () => fileDialog.close());
