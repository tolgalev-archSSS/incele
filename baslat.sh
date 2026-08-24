#!/usr/bin/env bash
# Tek komutla açılış — Bölüm 78.
#
# Kullanıcı isteği: "gövde klasöründeyken terminale 1234 yazınca tüm
# gerekli adımları yapsın ve direkt arayüz menüsünü açsın." Bu betik
# TEST_KILAVUZU.md'nin 0. adımındaki (venv, ollama, main.py) elle
# yapılan üç şeyi tek komuta indiriyor, dördüncü olarak `/arayuz`'ü
# otomatik tetikliyor.
#
# NOT: 486 testin tamamını her açılışta çalıştırmıyor (bilinçli) —
# bu bir doğrulama adımı, "aç ve kullan" adımı değil; her açılışta
# ~60 saniye beklemek gereksiz olurdu. Ayrıca test etmek istersen:
#   ./1234 --test
#
# Kullanım:  cd govde && ./1234
# (Windows'ta doğrudan çalışmaz — .venv\Scripts\activate farklıdır;
#  Git Bash/WSL içinden çalıştırılmalı.)

set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "Gövde: .venv yok — önce kurulum gerekiyor (bkz. GOVDE.md Bölüm 3):"
  echo "  python3 -m venv .venv && source .venv/bin/activate"
  echo "  pip install -r requirements.txt"
  exit 1
fi

# shellcheck disable=SC1091
source .venv/bin/activate

if [ "$1" = "--test" ]; then
  echo "Gövde: testler çalışıyor (486 test, ~60 sn)..."
  python3 -m unittest discover -s tests
  echo
fi

# Ollama zaten çalışıyorsa tekrar başlatmaya çalışma.
if python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=1)" 2>/dev/null; then
  echo "Gövde: ollama zaten çalışıyor."
else
  echo "Gövde: ollama arka planda başlatılıyor..."
  nohup ollama serve > /tmp/govde_ollama.log 2>&1 &
  sleep 2
fi

echo "Gövde: açılıyor, arayüz otomatik tetiklenecek..."
echo

# "/arayuz" ilk komut olarak main.py'ye gönderilir (tarayıcı açılır),
# ardından `cat` gerçek terminali devralır — sen normal kullanmaya
# devam edersin, hiçbir şey kaybolmaz.
{ echo "/arayuz"; cat; } | python3 main.py
