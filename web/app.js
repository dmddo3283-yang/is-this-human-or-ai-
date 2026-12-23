const form = document.querySelector("#classify-form");
const sequence = document.querySelector("#sequence");
const count = document.querySelector("#digit-count");
const submit = document.querySelector("#submit");
const clear = document.querySelector("#clear");
const error = document.querySelector("#error");
const result = document.querySelector("#result");
const status = document.querySelector("#result-status");
const source = document.querySelector("#example-source");

let config;
let request;
let requestNumber = 0;

function showError(message = "") {
  error.textContent = message;
  error.hidden = !message;
  sequence.setAttribute("aria-invalid", String(Boolean(message)));
}

function updateInput() {
  requestNumber += 1;
  request?.abort();
  request = undefined;
  const digits = sequence.value.replace(/[\s,]/g, "");
  const allowed = /^[1-9\s,]*$/.test(sequence.value);
  const length = config?.length ?? 30;
  count.textContent = `${digits.length} / ${length}`;
  count.classList.toggle("exceeded", digits.length > length);
  submit.disabled = !config || !allowed || digits.length !== length;
  submit.textContent = "분류하기";
  clear.disabled = !sequence.value;
  result.hidden = true;
  status.hidden = false;
  status.classList.remove("sr-only");
  status.textContent = "입력 대기";
  showError(allowed ? "" : "1~9 숫자와 공백, 쉼표만 입력할 수 있습니다.");
}

sequence.addEventListener("input", () => {
  source.textContent = `예시는 기존 Valid 자료의 앞 ${config?.length ?? 30}자리입니다.`;
  updateInput();
});

clear.addEventListener("click", () => {
  sequence.value = "";
  source.textContent = `예시는 기존 Valid 자료의 앞 ${config?.length ?? 30}자리입니다.`;
  updateInput();
  sequence.focus();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (submit.disabled) return;
  const current = ++requestNumber;
  request = new AbortController();
  const controller = request;
  submit.disabled = true;
  submit.textContent = "분류 중";
  status.hidden = false;
  status.classList.remove("sr-only");
  status.textContent = "분류 중";
  result.hidden = true;
  showError();
  try {
    const response = await fetch("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sequence: sequence.value }),
      signal: controller.signal,
    });
    const prediction = await response.json();
    if (current !== requestNumber) return;
    if (!response.ok) throw new Error(prediction.error || "분류하지 못했습니다. 다시 시도하세요.");
    document.querySelector("#prediction-label").textContent = prediction.label;
    const ending = prediction.label === "사람" ? "으로 분류했습니다." : "로 분류했습니다.";
    document.querySelector("#prediction-summary").textContent = ending;
    document.querySelector("#people-score").textContent = prediction.people_score.toFixed(3);
    document.querySelector("#score-fill").style.width = `${prediction.people_score * 100}%`;
    document.querySelector("#score-meter").setAttribute("aria-valuenow", prediction.people_score);
    document.querySelector("#threshold-marker").style.left = `${prediction.threshold * 100}%`;
    document.querySelector("#threshold-help").textContent =
      `사람 점수가 ${prediction.threshold.toFixed(2)} 이상이면 사람으로 분류합니다.`;
    document.querySelector("#repeat-rate").textContent =
      `${(prediction.features.repeat_rate * 100).toFixed(2)}%`;
    document.querySelector("#lag2-rate").textContent =
      `${(prediction.features.lag2_repeat_rate * 100).toFixed(2)}%`;
    result.hidden = false;
    status.textContent = prediction.label + ending;
    status.classList.add("sr-only");
  } catch (failure) {
    if (failure.name === "AbortError" || current !== requestNumber) return;
    showError(failure instanceof TypeError ? "서버에 연결할 수 없습니다. 다시 시도하세요." : failure.message);
    status.textContent = "분류 실패";
  } finally {
    if (current === requestNumber) {
      request = undefined;
      submit.disabled = false;
      submit.textContent = "분류하기";
    }
  }
});

async function initialize() {
  try {
    const response = await fetch("/api/config");
    if (!response.ok) throw new Error("서버에서 설정을 불러오지 못했습니다.");
    config = await response.json();
    document.querySelector("#model-name").textContent = `${config.model} · ${config.length}자리`;
    document.querySelector("#input-guide").textContent = `1~9 숫자 ${config.length}개를 입력하세요.`;
    source.textContent = `예시는 기존 Valid 자료의 앞 ${config.length}자리입니다.`;
    const buttons = document.querySelector("#example-buttons");
    for (const example of config.examples) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = example.name;
      button.addEventListener("click", () => {
        sequence.value = example.sequence;
        source.textContent = `Valid 표본 ${example.sample_id}`;
        updateInput();
      });
      buttons.append(button);
    }
    updateInput();
  } catch {
    showError("서버에 연결할 수 없습니다. 페이지를 새로고침하세요.");
    status.textContent = "연결 실패";
  }
}

initialize();
