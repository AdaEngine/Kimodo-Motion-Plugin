@tool(
    id: "org.adaengine.kimodo",
    name: "Kimodo",
    api: 2,
    platforms: ["windows", "linux"],
    permissions: ["editor.animations.read", "editor.animations.preview", "editor.animations.write"],
    placement: "menuBar",
    icon: "animation",
    context: "asset.model3D",
    panelID: "kimodo"
)
class Kimodo {
    @export var prompt = "";
    @export var duration = "4";
    @export var clipName = "Kimodo motion";
    @export var model = "";
    @export var status = "";
    @export var busy = false;
    @export var saving = false;
    @export var showForm = true;
    @export var showResult = false;
    @export var showGenerate = true;
    @export var modelLabel = "Model";
    @export var promptLabel = "Describe the movement";
    @export var promptHint = "Takes two steps and waves";
    @export var durationLabel = "Duration in seconds (1–10)";
    @export var clipLabel = "Clip name";
    @export var generateLabel = "Generate";
    @export var cancelLabel = "Cancel";
    @export var discardLabel = "Discard";
    @export var saveLabel = "Save Clip…";

    var russian = false;
    var result = "";
    var statusCode = "";

    func activate(editor) {
        editor.addPanel(id: "kimodo", title: "Kimodo", location: "right", ui: "Panel.ui");
    }

    func setLanguage(language) {
        russian = language == "ru";
        modelLabel = tr("Model", "Модель");
        promptLabel = tr("Describe the movement", "Опишите движение");
        promptHint = tr("Takes two steps and waves", "Делает два шага и машет рукой");
        durationLabel = tr("Duration in seconds (1–10)", "Длительность в секундах (1–10)");
        clipLabel = tr("Clip name", "Название клипа");
        generateLabel = tr("Generate", "Создать");
        cancelLabel = tr("Cancel", "Отмена");
        discardLabel = tr("Discard", "Отклонить");
        saveLabel = tr("Save Clip…", "Сохранить клип…");
        status = message(statusCode);
    }

    func generate(editor) {
        if (busy || showResult) { return; }
        if (prompt == "" || duration == "") { showStatus("invalidRequest"); return; }
        showStatus("preparing");
        busy = true;
        showGenerate = false;
        editor.requestExtension(["action": "run", "parameters": ["prompt": prompt, "duration": duration]]);
    }

    func cancel(editor) {
        editor.requestExtension(["action": "cancel"]);
    }

    func discard(editor) {
        if (saving) { return; }
        editor.requestExtension(["action": "discard", "result": result]);
    }

    func save(editor) {
        if (saving) { return; }
        if (clipName == "") { showStatus("invalidName"); return; }
        saving = true;
        showStatus("saving");
        editor.requestExtension(["action": "save", "result": result, "name": clipName]);
    }

    func onExtensionEvent(editor, notification) {
        var kind = notification["kind"];
        if (kind == "context") {
            setLanguage(notification["language"]);
            model = notification["model"];
        } else if (kind == "progress") {
            var code = notification["code"];
            if (code == "preparingRuntime" || code == "generating") { showStatus(code); }
        } else if (kind == "result") {
            result = notification["result"];
            editor.requestExtension(["action": "preview", "result": result]);
        } else if (kind == "previewed") {
            busy = false;
            showForm = false;
            showResult = true;
            clipName = tr("Kimodo motion", "Движение Kimodo");
            showStatus("previewed");
        } else if (kind == "failed") {
            busy = false;
            saving = false;
            if (!notification["hasResult"]) { showResult = false; showForm = true; result = ""; }
            showGenerate = !showResult;
            showStatus(notification["code"]);
        } else {
            busy = false;
            saving = false;
            showForm = true;
            showResult = false;
            showGenerate = true;
            result = "";
            showStatus("");
            if (kind == "saved") { showStatus("saved"); }
        }
    }

    func tr(english, translated) {
        if (russian) { return translated; }
        return english;
    }

    func showStatus(code) {
        statusCode = code;
        status = message(code);
    }

    func message(code) {
        if (code == "") { return ""; }
        if (code == "preparing") { return tr("Preparing Kimodo…", "Подготовка Kimodo…"); }
        if (code == "generating") { return tr("Generating movement…", "Создаём движение…"); }
        if (code == "previewed") { return tr("Previewing generated animation", "Предпросмотр созданной анимации"); }
        if (code == "saving") { return tr("Saving clip…", "Сохраняем клип…"); }
        if (code == "saved") { return tr("Clip saved", "Клип сохранён"); }
        if (code == "invalidName") { return tr("Enter a clip name.", "Введите название клипа."); }
        if (code == "invalidRequest") { return tr("Enter a description and a duration from 1 to 10 seconds.", "Укажите описание и длительность от 1 до 10 секунд."); }
        if (code == "unsupportedRig") { return tr("Open a humanoid with a supported rig.", "Откройте персонажа с поддерживаемым скелетом."); }
        if (code == "preparingRuntime") { return tr("Preparing the local runtime. The first run downloads Python and PyTorch.", "Подготовка локальной среды. При первом запуске скачиваются Python и PyTorch."); }
        if (code == "cudaUnavailable") { return tr("Check the NVIDIA driver and CUDA access on this computer.", "Проверьте драйвер NVIDIA и доступ к CUDA на этом компьютере."); }
        if (code == "modelAccessRequired") { return tr("Get Llama 3 access on Hugging Face and run hf auth login on this computer.", "Получите доступ к Llama 3 на Hugging Face и выполните hf auth login на этом компьютере."); }
        if (code == "runtimeMissing") { return tr("Check the Kimodo installation and retry.", "Проверьте установку Kimodo и повторите попытку."); }
        if (code == "workerUnavailable") { return tr("Install the Kimodo package for this operating system and retry.", "Установите пакет Kimodo для этой операционной системы и повторите попытку."); }
        if (code == "timedOut") { return tr("The job timed out. Retry to reuse downloaded files.", "Время выполнения истекло. Повторите запуск, чтобы использовать скачанные файлы."); }
        if (code == "busy") { return tr("Kimodo is already running.", "Kimodo уже запущен."); }
        if (code == "unavailable") { return tr("The target changed. Reopen Kimodo on the active model.", "Цель изменилась. Откройте Kimodo для активной модели."); }
        if (code == "saveFailed") { return tr("Could not save the clip. Check the project and try again.", "Не удалось сохранить клип. Проверьте проект и повторите попытку."); }
        return tr("Kimodo could not generate a clip. Check the setup and retry.", "Kimodo не смог создать клип. Проверьте настройки и повторите попытку.");
    }
}
