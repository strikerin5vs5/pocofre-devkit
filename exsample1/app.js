import { DEFAULT_MAX_MATCH_RATIO, findBestMatch } from '../shared/fuzzy-match.js';

const heroImage = document.getElementById('heroImage');
const heroVideo = document.getElementById('heroVideo');
const title = document.getElementById('title');
const status = document.getElementById('status');
const receivedData = document.getElementById('receivedData');
let imageTransitionToken = 0;
let activeImage = heroImage;
let secondaryImage = null;

const rules = {
  'しんかんせん': { jp: '新幹線', image: './assets/img/shinkansen.png' },
  'でんしゃ': { jp: '電車', image: './assets/img/densya.png' },
  'こんにちは': { jp: 'こんにちは', image: './assets/img/konnichiwa.png' },
  'よろしくおねがいします': { jp: 'よろしくお願いします', image: './assets/img/yoroshikuonegaishimasu.png' },
};

const MAX_MATCH_RATIO = DEFAULT_MAX_MATCH_RATIO;
const SHOW_RECEIVED_DATA = true;

function findBestRule(rawReading) {
  const matched = findBestMatch(
    rawReading,
    Object.entries(rules).map(([key, rule]) => ({
      key,
      rule,
      value: key,
    })),
    { maxMatchRatio: MAX_MATCH_RATIO },
  );
  if (!matched) return null;

  return {
    key: matched.key,
    rule: matched.rule,
    score: matched.score,
    normalizedInput: matched.normalizedInput,
  };
}

function wait(ms) {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

function nextFrame() {
  return new Promise((resolve) => {
    window.requestAnimationFrame(() => resolve());
  });
}

function log(message) {
  if (status) {
    status.textContent = message;
  }
  if (window.AndroidOverlay && typeof window.AndroidOverlay.log === 'function') {
    window.AndroidOverlay.log(message);
  } else {
    console.log(message);
  }
}

function updateReceivedData(rawReading) {
  if (!receivedData) return;
  if (!SHOW_RECEIVED_DATA) {
    receivedData.hidden = true;
    receivedData.textContent = '';
    return;
  }

  const value = String(rawReading ?? '').trim();
  if (!value) {
    receivedData.hidden = true;
    receivedData.textContent = '';
    return;
  }

  receivedData.hidden = false;
  receivedData.textContent = `受信データ: ${value}`;
}

function resetImageState() {
  heroImage.classList.remove('is-fading-in', 'is-fading-out');
  heroImage.style.opacity = '1';
  if (secondaryImage) {
    secondaryImage.classList.remove('is-fading-in', 'is-fading-out');
    secondaryImage.style.opacity = '1';
  }
}

function ensureSecondaryImage() {
  if (secondaryImage) {
    return secondaryImage;
  }

  secondaryImage = heroImage.cloneNode(false);
  secondaryImage.hidden = true;
  secondaryImage.removeAttribute('id');
  heroImage.parentElement.appendChild(secondaryImage);
  return secondaryImage;
}

function getInactiveImage() {
  const fallbackImage = ensureSecondaryImage();
  return activeImage === heroImage ? fallbackImage : heroImage;
}

function clearStage({ clearReceived = false } = {}) {
  imageTransitionToken += 1;
  heroVideo.pause();
  heroVideo.hidden = true;
  heroVideo.removeAttribute('src');
  heroImage.hidden = true;
  heroImage.removeAttribute('src');
  if (secondaryImage) {
    secondaryImage.hidden = true;
    secondaryImage.removeAttribute('src');
  }
  activeImage = heroImage;
  resetImageState();
  heroImage.style.zIndex = '1';
  if (secondaryImage) {
    secondaryImage.style.zIndex = '1';
  }
  if (clearReceived) {
    updateReceivedData('');
  }
}

async function animateOpacity(element, fromOpacity, toOpacity, durationMs) {
  element.style.transition = 'none';
  element.style.opacity = String(fromOpacity);
  void element.offsetWidth;

  await nextFrame();

  element.style.transition = `opacity ${durationMs}ms ease`;
  element.style.opacity = String(toOpacity);

  await Promise.race([
    new Promise((resolve) => {
      const handleTransitionEnd = (event) => {
        if (event.target !== element || event.propertyName !== 'opacity') {
          return;
        }
        element.removeEventListener('transitionend', handleTransitionEnd);
        resolve();
      };

      element.addEventListener('transitionend', handleTransitionEnd);
    }),
    wait(durationMs + 100),
  ]);

  element.style.transition = '';
}

async function showImageWithFade(src) {
  const token = ++imageTransitionToken;
  const nextImage = getInactiveImage();
  const previousImage = !activeImage.hidden && activeImage.getAttribute('src') ? activeImage : null;

  heroVideo.pause();
  heroVideo.hidden = true;
  heroVideo.removeAttribute('src');

  nextImage.classList.remove('is-fading-in', 'is-fading-out');
  nextImage.hidden = false;
  nextImage.style.opacity = '0';
  nextImage.style.zIndex = previousImage ? '1' : '2';

  await new Promise((resolve) => {
    nextImage.onload = () => {
      nextImage.onload = null;
      nextImage.onerror = null;
      resolve();
    };
    nextImage.onerror = () => {
      nextImage.onload = null;
      nextImage.onerror = null;
      resolve();
    };
    nextImage.src = src;
    if (nextImage.complete) {
      nextImage.onload();
    }
  });

  if (token !== imageTransitionToken) {
    return;
  }

  if (previousImage) {
    previousImage.classList.remove('is-fading-in');
    previousImage.classList.add('is-fading-out');
    previousImage.style.zIndex = '2';
    await animateOpacity(previousImage, 1, 0, 500);
    if (token !== imageTransitionToken) {
      return;
    }

    previousImage.hidden = true;
    previousImage.removeAttribute('src');
    previousImage.classList.remove('is-fading-out');
    previousImage.style.opacity = '1';
  }

  nextImage.classList.add('is-fading-in');
  nextImage.style.zIndex = '2';
  await animateOpacity(nextImage, 0, 1, 1000);
  if (token !== imageTransitionToken) {
    return;
  }

  nextImage.classList.remove('is-fading-in');
  activeImage = nextImage;
}

window.onOverlayShown = function onOverlayShown(payload) {
  log(`overlay shown: ${payload?.url ?? 'unknown'}`);
};

window.onOverlayHidden = function onOverlayHidden() {
  clearStage({ clearReceived: true });
  title.textContent = '';
  log('overlay hidden');
};

window.onRecognitionResult = async function onRecognitionResult(payload) {
  const rawReading = String(payload?.surface ?? payload?.reading ?? '');
  updateReceivedData(rawReading);
  const match = findBestRule(rawReading);

  if (!match) {
    clearStage();
    title.textContent = '';
    log(`rule missing: ${rawReading}`);
    return;
  }

  const { key, rule, score } = match;
  title.textContent = rule.jp ?? key;

  if (rule.video) {
    clearStage();
    heroVideo.src = rule.video;
    heroVideo.hidden = false;
    heroVideo.play().catch(() => log(`video autoplay blocked: ${rawReading}`));
  } else if (rule.image) {
    await showImageWithFade(rule.image);
  }

  log(`recognition: ${rawReading} -> ${key} (${score.toFixed(2)})`);
};
