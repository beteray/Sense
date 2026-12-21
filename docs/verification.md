# Co sprawdzono

Pomiary z jednego pełnego przebiegu na maszynie chmurowej Linux x86-64, Python 3.12.14, 4 rdzenie dostępne według limitu cgroup. Bez GPU i Windows. Wynik może się zmieniać wraz z obciążeniem komputera. Liczby w tabeli dotyczą czasu do odpowiedzi dla **wcześniej rozpoznanych poleceń tekstowych**.

| Pomiar | Próby po rozgrzaniu | Mediana | p95 | p99 | Maksimum |
| --- | ---: | ---: | ---: | ---: | ---: |
| `tests.bench` od wysłania przez lokalny WebSocket do odebrania i dekodowania JSON | 1000 | 0,0682 ms | 0,2099 ms | 0,3119 ms | 2,2913 ms |
| `tests.ui` od zdarzenia Enter w Chromium do zmiany DOM z wynikiem | 100 | 2,5 ms | 4,7 ms | 15,1 ms | 28,7 ms |

Pierwszy test wykonuje 40 rozgrzewek i powtarza cztery polecenia matematyczne lub pomocy. Drugi wykonuje 10 rozgrzewek i powtarza naprzemiennie dwa działania w interfejsie. Oba sprawdzają treść odpowiedzi. Wyniki nie obejmują opóźnienia fizycznej klawiatury, wyświetlenia pikseli, końca wypowiedzi, modelu językowego ani uruchomienia zewnętrznego programu.

## Wyniki funkcjonalne

- 17 testów `unittest` przeszło. Obejmują m.in. odmianę liczb, arytmetykę, niejednoznaczność etykiet, jednorazowe potwierdzenia, przerwanie strumienia, skróty i komunikację z testowym serwerem zgodnym z protokołem Ollamy.
- Próba `tests.speech` po załadowaniu modeli przeszła dla obu zdań syntetycznych. Dla polskiego synteza zajęła 198 ms, a rozpoznanie 1820 ms. Dla angielskiego odpowiednio 181 i 1430 ms. Dwie próbki nie wystarczają do oceny jakości rozpoznawania prawdziwych głosów.
- Test przeglądarkowy przeszedł dla minutnika, historii, zmiany języka, zapisanego skrótu, wąskiego widoku i nagrania podanego przez wirtualny mikrofon. Piper wygenerował polskie pytanie, a Whisper rozpoznał „Ile to 42 x 8?”. Interfejs zwrócił 336. W oddzielnej próbie dwuczęściowy strumień testowy sprawdził, że odczyt pierwszego zdania zaczyna się przed wygenerowaniem kolejnego. Synteza i odtwarzanie były rzeczywiste.
- W osobnym procesie aplikacji potwierdzono poprawny wynik obliczenia, komunikat o braku modelu oraz zakończenie minutnika. Sprawdzono sumy archiwów instalatora Windows, rozpakowano wydanie Ollamy i potwierdzono obecność wymaganych eksportów bibliotek CUDA. Ruff nie zgłosił błędów.

## Czego nie sprawdzono w chmurze

Środowisko nie ma Windows ani dostępnego GPU NVIDIA. Polityka sieciowa blokuje rejestr Ollamy. Nie uruchomiono natywnej instalacji Windows, generowania odpowiedzi przez Qwen, analizy rzeczywistych obrazów przez ten model, integracji ze sprzętowym mikrofonem, skrótu globalnego, przypięcia okna, natywnego kliknięcia ani CUDA. Wyniki z chmury nie dowodzą osiągnięcia 30 ms na docelowym PC.

**Test.cmd** powtarza testy automatyczne na Windows i dodaje następujące kontrole.

1. Własne okno Windows Forms, sprawdzenie zrzutu oraz wywołania przycisku przez UI Automation. Test oczekuje zmiany tytułu okna i nie klika w osobiste aplikacje.
2. Wywołanie `nvidia-smi` oraz obliczenie cuBLAS SAXPY z porównaniem 4096 wyników z oczekiwanymi wartościami CPU.
3. Dwa pytania do lokalnego Qwen w językach polskim i angielskim, rozpoznanie koloru syntetycznego obrazu oraz sprawdzenie zajętości VRAM modelu. Raport zapisuje czas pierwszego fragmentu i całej odpowiedzi.
4. Raport w `.reports` z wynikami poszczególnych prób i kodem wyjścia różnym od zera przy błędzie. Test automatyczny korzysta z nagrania, więc jakość własnego mikrofonu, globalny skrót oraz przypięcie okna trzeba ocenić w aplikacji.
