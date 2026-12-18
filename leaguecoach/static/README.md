# Review page

Plain HTML, CSS and JavaScript modules, no build step: edit a file and reload the page.

| File | What it does |
| --- | --- |
| `index.html` | The page shell: sidebar, top bar for small windows, main area |
| `css/tokens.css` | Every colour, font size, spacing and radius. Change the look here |
| `css/base.css` | Resets, type, buttons and form fields |
| `css/layout.css` | How the page arranges itself at each window size |
| `css/components.css` | Styles for each part below |
| `js/main.js` | Wiring: loading games, the address bar (`#match/death`), drawer, keyboard |
| `js/api.js` | Every call to the local server (`leaguecoach/web.py`) |
| `js/list.js` | Game list in the sidebar |
| `js/header.js` | Match header, the game strip with each death on it, death tabs |
| `js/player.js` | Clip player: vision switch, scrub bar with review markers, controls |
| `js/review.js` | The review cards |
| `js/map.js` | Map with a pin for each death |
| `js/notes.js` | Your notes, saved as you type |

## Window sizes

The sidebar turns into a slide-in drawer below 960 px. Everything inside the main area responds
to the main area's own width (CSS container queries), so it also works in a split-screen window:

- under 860 px: one column, the video sticks to the top while you scroll the review
- 860 px and up: video and notes on the left (sticky), review on the right
- 1500 px and up (ultrawide): the video is capped by the window height and the review cards
  flow into two columns
- touch screens get 44 px controls; phones held sideways drop the sticky video

To open it on a phone or tablet on the same Wi-Fi, run `python -m leaguecoach.web --lan`.
