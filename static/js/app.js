document.addEventListener("DOMContentLoaded", () => {
    const uploadForm = document.getElementById("uploadForm");
    const fileInput = document.getElementById("sourceFile");
    const dropZone = document.getElementById("dropZone");
    const selectedFile = document.getElementById("selectedFile");
    const fileName = document.getElementById("fileName");
    const fileSize = document.getElementById("fileSize");
    const removeFileButton = document.getElementById("removeFile");
    const analyzeButton = document.getElementById("analyzeButton");
    const uploadMessage = document.getElementById("uploadMessage");

    const MAX_SIZE = 2 * 1024 * 1024;

    const ALLOWED_EXTENSIONS = [
        "py", "js", "java", "c", "cpp", "php", "html", "txt"
    ];

    let currentFile = null;

    function showMessage(message, type = "info") {
        uploadMessage.textContent = message;
        uploadMessage.className = "upload-message " + type;
    }

    function formatFileSize(bytes) {
        if (bytes < 1024) {
            return bytes + " bytes";
        }

        if (bytes < 1024 * 1024) {
            return (bytes / 1024).toFixed(1) + " KB";
        }

        return (bytes / (1024 * 1024)).toFixed(2) + " MB";
    }

    function validateFile(file) {
        if (!file) {
            return "Please select a file.";
        }

        const extension = file.name.split(".").pop().toLowerCase();

        if (!file.name.includes(".") ||
            !ALLOWED_EXTENSIONS.includes(extension)) {
            return "Unsupported file type. Please select a supported source file.";
        }

        if (file.size > MAX_SIZE) {
            return "File is too large. Maximum allowed size is 2 MB.";
        }

        if (file.size === 0) {
            return "The selected file is empty.";
        }

        return null;
    }

    function selectFile(file) {
        const error = validateFile(file);

        if (error) {
            currentFile = null;
            fileInput.value = "";
            selectedFile.hidden = true;
            analyzeButton.disabled = true;
            showMessage(error, "error");
            return;
        }

        currentFile = file;

        fileName.textContent = file.name;
        fileSize.textContent = formatFileSize(file.size);

        selectedFile.hidden = false;
        analyzeButton.disabled = false;

        showMessage("File selected successfully.", "success");
    }

    function clearFile() {
        currentFile = null;
        fileInput.value = "";
        selectedFile.hidden = true;
        analyzeButton.disabled = true;
        showMessage("");
    }

    fileInput.addEventListener("change", () => {
        const file = fileInput.files[0];

        if (file) {
            selectFile(file);
        }
    });

    removeFileButton.addEventListener("click", clearFile);

    // Drag and drop
    ["dragenter", "dragover"].forEach(eventName => {
        dropZone.addEventListener(eventName, event => {
            event.preventDefault();
            event.stopPropagation();
            dropZone.classList.add("drag-over");
        });
    });

    ["dragleave", "drop"].forEach(eventName => {
        dropZone.addEventListener(eventName, event => {
            event.preventDefault();
            event.stopPropagation();
            dropZone.classList.remove("drag-over");
        });
    });

    dropZone.addEventListener("drop", event => {
        const file = event.dataTransfer.files[0];

        if (file) {
            selectFile(file);
        }
    });

    async function readResponse(response) {
        let data;

        try {
            data = await response.json();
        } catch {
            throw new Error("The server returned an invalid response.");
        }

        if (!response.ok || !data.success) {
            throw new Error(data.error || "Something went wrong.");
        }

        return data;
    }

    async function analyzeUploadedFile(analyzeUrl) {
        showMessage("Analyzing your source code. Please wait...", "info");

        const response = await fetch(analyzeUrl, {
            method: "POST"
        });

        const data = await readResponse(response);

        showMessage("Analysis completed. Opening your results...", "success");

        window.location.href = data.result_url;
    }

    // Upload and analyze
    uploadForm.addEventListener("submit", async event => {
        event.preventDefault();

        if (!currentFile) {
            showMessage("Please select a source file first.", "error");
            return;
        }

        const error = validateFile(currentFile);

        if (error) {
            showMessage(error, "error");
            return;
        }

        const formData = new FormData();
        formData.append("source_file", currentFile);

        analyzeButton.disabled = true;
        analyzeButton.textContent = "Uploading...";

        try {
            showMessage("Uploading your source file...", "info");

            const uploadResponse = await fetch("/api/upload", {
                method: "POST",
                body: formData
            });

            const uploadData = await readResponse(uploadResponse);

            await analyzeUploadedFile(uploadData.analyze_url);

        } catch (error) {
            showMessage(error.message || "Upload or analysis failed.", "error");
            analyzeButton.disabled = false;
            analyzeButton.innerHTML = 'Analyze code <span>→</span>';
        }
    });

    // Analyze an existing uploaded file
    document.querySelectorAll(".analyze-existing").forEach(button => {
        button.addEventListener("click", async () => {
            const analyzeUrl = button.dataset.url;

            if (!analyzeUrl) {
                return;
            }

            const originalText = button.textContent;

            button.disabled = true;
            button.textContent = "Analyzing...";

            try {
                const response = await fetch(analyzeUrl, {
                    method: "POST"
                });

                const data = await readResponse(response);

                window.location.href = data.result_url ||
                    button.dataset.result;

            } catch (error) {
                alert(error.message || "Analysis failed.");
                button.disabled = false;
                button.textContent = originalText;
            }
        });
    });

    // Delete an uploaded file and its analysis
    document.querySelectorAll(".delete-button").forEach(button => {
        button.addEventListener("click", async () => {
            const uploadId = button.dataset.id;

            if (!uploadId) {
                return;
            }

            const confirmed = window.confirm(
                "Are you sure you want to delete this upload and its analysis?"
            );

            if (!confirmed) {
                return;
            }

            button.disabled = true;

            try {
                const response = await fetch(
                    `/api/delete/${encodeURIComponent(uploadId)}`,
                    { method: "DELETE" }
                );

                const data = await readResponse(response);

                const row = document.getElementById(
                    `history-${uploadId}`
                );

                if (row) {
                    row.remove();
                }

                window.location.reload();

            } catch (error) {
                alert(error.message || "Could not delete this upload.");
                button.disabled = false;
            }
        });
    });
});
