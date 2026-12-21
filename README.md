# Sense

Lokalny asystent głosowy dla Windows 11 x64. Rozpoznaje polski i angielski, odpowiada głosem, obsługuje skróty i pomaga znaleźć przyciski w oknie aplikacji. To pierwsza wersja rozwojowa. [Wyniki testów i zakres weryfikacji](docs/verification.md) · [Analiza innych projektów](docs/research.md)

![Sense, ekran startowy w Chromium](docs/sense.png)

## Uruchomienie na Windows 11

1. [Pobierz ZIP](https://github.com/beteray/Sense/archive/refs/heads/main.zip) i **rozpakuj** do folderu, w którym możesz zapisywać pliki. Przygotuj ok. 16 GB wolnego miejsca, Microsoft Edge i aktualny sterownik NVIDIA.
2. Przy połączeniu z internetem otwórz **Setup.cmd**. Instalator pobierze uv, Python 3.12 w razie potrzeby, biblioteki, modele głosu, przenośną Ollamę i Qwen3-VL 8B. Weryfikuje sumy archiwów uv, Ollamy i modeli mowy. Ollama sprawdza pobrane warstwy modelu. Pliki modelu Qwen mogą zająć kilka GB. Poczekaj na komunikat „Ready”.
3. Zamknij inne instancje Sense i otwórz **Test.cmd**. Test otworzy własne okno z jednym przyciskiem, uruchomi Edge w tle, sprawdzi mowę, CUDA i odpowiedzi Qwen. Zapisze raport w folderze `.reports`. W razie błędu sprawdź pozycję oznaczoną `FAIL`.
4. Otwórz **Start.cmd**. Po instalacji można odłączyć internet. Pozostaw okno konsoli otwarte podczas pracy. Zakończenie pracy nastąpi kilka sekund po zamknięciu okna Sense.

Aplikacja nie wymaga klucza API. Nie uruchamiaj jej jako administrator. Przy pierwszym użyciu mikrofonu zezwól na dostęp w oknie Edge. Przy problemach sprawdź **Ustawienia Windows → Prywatność i zabezpieczenia → Mikrofon** oraz dostęp dla aplikacji klasycznych. Przeglądarka może ponowić pytanie po zmianie portu lokalnego.

## Obsługa

| Chcę | Jak to zrobić |
| --- | --- |
| Wysłać pojedyncze polecenie | Naciśnij ikonę mikrofonu lub Alt+M. Pauza kończy nagranie. Ponowne naciśnięcie wysyła je wcześniej. |
| Mówić z innego okna | Ctrl+Alt+Spacja, jeśli Windows udostępnił ten skrót. Aktywna kombinacja jest widoczna pod polem tekstowym. |
| Rozmawiać głosowo | Przy pustym polu wybierz niebieską falę. Po odczytaniu odpowiedzi mikrofon włączy się ponownie. Esc przerywa rozmowę. |
| Zadać pytanie po angielsku | Napisz lub powiedz np. „Why is the sky blue?”. Zmianę języka interfejsu znajdziesz w ustawieniach. |
| Zapytać o wybrane okno | Kliknij **Opisz ekran** albo **+**, wybierz widoczne okno, sprawdź miniaturę, wpisz pytanie i wyślij. Kliknięcie miniatury powiększa podgląd. |
| Znaleźć następny krok | Po dołączeniu okna zaznacz **Prowadź** i opisz cel. Qwen może zaproponować jeden przycisk. Przed kliknięciem sprawdź nazwę okna, etykietę i zaznaczenie. Do kolejnego kroku załącz aktualny obraz. |
| Przypiąć okno | W oknie aplikacji Edge kliknij ikonę małego okna na górnym pasku. Kliknij ponownie, aby przywrócić rozmiar. |
| Zapamiętać własną frazę | **Ustawienia → Moje skróty**. Wpisz np. „Tryb skupienia” i w osobnych wierszach „Otwórz Notatnik” oraz „Ustaw minutnik na 25 minut”. Zapisz i wypowiedz frazę. |

### Polecenia działające bez modelu językowego

- „Ile to czterdzieści dwa razy osiem?”, „What is (120 + 8) / 4?”, „Która godzina?”, „What day is it?”
- „Ustaw minutnik na pięć minut”, „Cancel timer”. Jest jeden aktywny minutnik na okno Sense. Nowy zastępuje poprzedni. Zamknięcie aplikacji kończy odliczanie.
- „Otwórz Notatnik”, „Open Calculator”, „Uruchom Paint”, „Otwórz Eksplorator plików”, „Open Task Manager”.
- „Głośniej”, „Ciszej”, „Przełącz wyciszenie”, „Next track”, „Previous track”. Klawisz Play/Pause przełącza stan odtwarzacza.
- „Pokaż przyciski”, „Wskaż Zapisz”, „Click Save”. Te polecenia odnoszą się do pierwszego widocznego okna poza Sense w kolejności pulpitu. Wymagają dostępnych kontrolek Windows UI Automation. Przy kilku takich samych etykietach Sense wstrzymuje działanie.

Skróty przyjmują od jednego do czterech kroków. Polecenia mogą od razu otworzyć aplikację, zmienić dźwięk lub minutnik. Kliknięć, podglądów ekranu i dowolnych programów nie można dodać do skrótu. Po błędzie wykonane już kroki pozostają w mocy.

## Prywatność i granice działania

- W czasie pracy klient łączy się przez WebSocket z procesem na `127.0.0.1`. Sense uruchamia lokalną Ollamę na porcie 11439 z wyłączoną chmurą. Instalacja i aktualizacja zależności wymagają sieci. Sense nie kontroluje ruchu innych aplikacji, w tym usług systemowych Edge.
- Mikrofon włącza się na żądanie. Nagranie trwa do 25 sekund. Aplikacja nie zapisuje plików audio ani zrzutów. Wyświetlone podglądy pozostają w bieżącym widoku. Historia do 60 par pytań i odpowiedzi jest dostępna do zamknięcia sesji. Model otrzymuje najwyżej 12 ostatnich wiadomości tekstowych. **Nowa rozmowa** resetuje kontekst. Historia ma oddzielny przycisk czyszczenia.
- Użytkownik decyduje o dołączeniu obrazu do modelu. W trybie prowadzenia model otrzymuje także etykiety dostępnych kontrolek. Polecenia wskazania oraz kliknięcia generują lokalny podgląd okna. Przed każdym kliknięciem wymagane jest osobne potwierdzenie ważne 25 sekund. Sense ponownie sprawdza tożsamość okna i elementu. Nie zatwierdzaj nieoczekiwanych operacji.
- Trwałe skróty są zapisane jawnie w `%LOCALAPPDATA%\Sense\shortcuts.json`. Profil Edge w katalogu `Web` obok pliku może zawierać ustawienia i uprawnienia. Modele głosu znajdują się w `.models`, narzędzia w `.tools`, a wagi Qwen w katalogu modeli Ollamy.
- Docelowy profil wykorzystuje procesor do Whisper small INT8 i głosów Piper Gosia/Lessac. Ollama może umieścić Qwen3-VL na GPU. Limit kontekstu to 8192 tokeny, jedna równoczesna generacja i jeden załadowany model Ollamy. Faktyczne użycie VRAM sprawdza **Test.cmd**.

## Dla programistów

Z katalogu repozytorium na Linuksie x64 z uv i Chromium można uruchomić poniższe polecenia. Na Windows przygotuj środowisko przez Setup.cmd i użyj `.venv\Scripts\python.exe` zamiast `.venv/bin/python`.

```bash
uv sync --locked --python 3.12 --system-certs
.venv/bin/python -m sense.models
.venv/bin/python -m unittest -v
.venv/bin/python -m tests.speech
.venv/bin/python -m tests.ui
.venv/bin/python -m tests.bench
.venv/bin/python -m sense --headless
```

Tryb headless wypisuje lokalny adres interfejsu, proces zatrzymuje Ctrl+C. Na Linuksie integracja z pulpitem Windows jest niedostępna. Do swobodnej rozmowy na Linuksie potrzebny jest lokalnie zainstalowany program Ollama z wcześniej pobranym `qwen3-vl:8b`. Jeżeli modelu brakuje, interfejs sygnalizuje to przy pytaniu ogólnym, a wbudowane komendy nadal działają.
