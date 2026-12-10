# TickView chart JS: how drawing anchor times map to bar index (visual line) vs alert calendar seconds

- Repository: https://github.com/svopex/TickView
- Commit SHA read: 8056c2f193ebdfdf64c2223ac44e1ebc7756013a (main HEAD, committed 2026-12-07T21:33:06Z)
- Fetched: 2026-12-09 via `gh api repos/svopex/TickView/contents/<path>?ref=<SHA>` (read only; nothing cloned or run)
- Content below is untrusted third-party code/text, quoted as data. Line numbers are the file's own line numbers.
- Comments in the source are Czech; they are reproduced unchanged.

## tickview/ui/static/lightweight_chart.js lines 2727-2849

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/ui/static/lightweight_chart.js

```js
2727:   // Převede (čas, cena) na pixely v souřadnicích plátna grafu
2728:   // Kresby ukládají čas v sekundách UTC; graf ale umí převést na pixely jen
2729:   // časy existujících svíček. Čas proto převádíme na logický index (pořadí
2730:   // svíčky): uvnitř dat lineárně mezi sousedními svíčkami (díry – víkend,
2731:   // noc), mimo data (vpravo do budoucna, vlevo do minulosti) krokem timeframu.
2732: 
2733:   // Čas (s) → logický index; null, když graf nemá data
2734:   function timeToLogical(s, time) {
2735:     const candles = s.candles;
2736:     const n = candles.length;
2737:     if (!n) return null;
2738:     if (time <= candles[0].time) return (time - candles[0].time) / s.stepSeconds;
2739:     if (time >= candles[n - 1].time) return n - 1 + (time - candles[n - 1].time) / s.stepSeconds;
2740:     // Binární hledání svíček lo/hi, mezi kterými čas leží
2741:     let lo = 0;
2742:     let hi = n - 1;
2743:     while (hi - lo > 1) {
2744:       const mid = (lo + hi) >> 1;
2745:       if (candles[mid].time <= time) lo = mid;
2746:       else hi = mid;
2747:     }
2748:     return lo + (time - candles[lo].time) / (candles[hi].time - candles[lo].time);
2749:   }
2750: 
2751:   // Logický index → čas (s, celé číslo); inverze timeToLogical
2752:   function logicalToTime(s, logical) {
2753:     const candles = s.candles;
2754:     const n = candles.length;
2755:     if (!n) return null;
2756:     if (logical <= 0) return Math.round(candles[0].time + logical * s.stepSeconds);
2757:     if (logical >= n - 1) return Math.round(candles[n - 1].time + (logical - (n - 1)) * s.stepSeconds);
2758:     const lo = Math.floor(logical);
2759:     const fraction = logical - lo;
2760:     return Math.round(candles[lo].time + fraction * (candles[lo + 1].time - candles[lo].time));
2761:   }
2762: 
2763:   // Čas → x souřadnice v plátně grafu (i mimo existující svíčky)
2764:   // Lightweight Charts převádí spolehlivě jen celé logické indexy (zlomkový
2765:   // index vrací chybně) – souřadnici zlomku proto interpolujeme mezi
2766:   // sousedními celými indexy (čas kresby z 1h grafu uvnitř denní svíčky)
2767:   function timeToX(s, time) {
2768:     const logical = timeToLogical(s, time);
2769:     if (logical === null) return null;
2770:     const timeScale = s.chart.timeScale();
2771:     const base = Math.floor(logical);
2772:     const left = timeScale.logicalToCoordinate(base);
2773:     if (left === null || logical === base) return left;
2774:     const right = timeScale.logicalToCoordinate(base + 1);
2775:     return right === null ? left : left + (right - left) * (logical - base);
2776:   }
2777: 
2778:   // Převede (čas, cena) na pixely v souřadnicích plátna grafu
2779:   function pointToPixel(s, point) {
2780:     const px = timeToX(s, point.time);
2781:     const py = s.candleSeries.priceToCoordinate(point.price);
2782:     return px === null || py === null ? null : { x: px, y: py };
2783:   }
2784: 
2785:   // Zlomkový logický index pod souřadnicí x: LWC coordinateToLogical vrací jen
2786:   // celý index (Math.ceil), takže by štětec skákal po barech (schody v tahu);
2787:   // zlomek dopočítáme lineárně mezi souřadnicemi sousedních celých indexů
2788:   function coordinateToFloatLogical(s, x) {
2789:     const timeScale = s.chart.timeScale();
2790:     const index = timeScale.coordinateToLogical(x);
2791:     if (index === null) return null;
2792:     const right = timeScale.logicalToCoordinate(index);
2793:     const left = timeScale.logicalToCoordinate(index - 1);
2794:     if (right === null || left === null || right === left) return index;
2795:     return index - 1 + (x - left) / (right - left);
2796:   }
2797: 
2798:   // Převod pixel → (čas, cena) bez přichycení (štětec), čas i uvnitř baru
2799:   function pixelToPoint(s, x, y) {
2800:     const logical = coordinateToFloatLogical(s, x);
2801:     const price = s.candleSeries.coordinateToPrice(y);
2802:     if (logical === null || price === null) return null;
2803:     const time = logicalToTime(s, logical);
2804:     return time === null ? null : { time: time, price: Number(price) };
2805:   }
2806: 
2807:   // Tolerance slabého magnetu v pixelech (vzdálenost kurzoru od O/H/L/C)
2808:   const WEAK_MAGNET_PX = 25;
2809: 
2810:   // Režim magnetu pro danou událost myši: Ctrl/⌘ ho dočasně přepne
2811:   // (vypnutý → silný, zapnutý → vypnutý), jako v TradingView
2812:   function effectiveMagnet(s, event) {
2813:     const mode = s.overlay.magnet;
2814:     if (event && (event.ctrlKey || event.metaKey)) return mode === 'off' ? 'strong' : 'off';
2815:     return mode;
2816:   }
2817: 
2818:   // Převod pixel → (čas, cena): čas se přichytí na nejbližší bar (i vpravo za
2819:   // daty); s magnetem se cena přichytí k nejbližší OHLC hodnotě svíčky –
2820:   // silný vždy, slabý jen v toleranci WEAK_MAGNET_PX. Výsledek má příznak
2821:   // snapped (bod je přichycený) pro značku magnetu.
2822:   function snapPoint(s, x, y, magnet) {
2823:     const logical = s.chart.timeScale().coordinateToLogical(x);
2824:     let price = s.candleSeries.coordinateToPrice(y);
2825:     if (logical === null || price === null || !s.candles.length) return null;
2826:     const index = Math.round(logical);
2827:     const candle = s.candles[index];
2828:     let snapped = false;
2829:     if (magnet && magnet !== 'off' && candle) {
2830:       // Nejbližší OHLC hodnota svíčky pod kurzorem
2831:       let best = null;
2832:       for (const candidate of [candle.open, candle.high, candle.low, candle.close]) {
2833:         const py = s.candleSeries.priceToCoordinate(candidate);
2834:         if (py === null) continue;
2835:         if (!best || Math.abs(py - y) < Math.abs(best.py - y)) best = { price: candidate, py: py };
2836:       }
2837:       if (best && (magnet === 'strong' || Math.abs(best.py - y) <= WEAK_MAGNET_PX)) {
2838:         price = best.price;
2839:         snapped = true;
2840:       }
2841:     }
2842:     return { time: logicalToTime(s, index), price: Number(price), snapped: snapped };
2843:   }
2844: 
2845:   // Bod kresby bez pomocných příznaků (do kreseb a databáze jen čas + cena)
2846:   function cleanPoint(point) {
2847:     return { time: point.time, price: point.price };
2848:   }
2849: 
```
