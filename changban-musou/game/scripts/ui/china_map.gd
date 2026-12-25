class_name ChinaMap
extends RefCounted
## Parchment and ink-wash map of East China in the Han period, drawn with canvas calls only (no texture, no shader).
## All geometry comes from hand-written lon/lat polylines. It is projected, smoothed, and cached once in static arrays
## (the stage is always 1920x1080, so the map rectangle never changes). draw() only replays the cached arrays.
## Layers: paper, land washes, sea, coast, mountains, lakes, rivers, Great Wall, names, grain, edges, compass, scale.

const LON0 := 98.6
const LON1 := 125.6
const LAT0 := 19.6
const LAT1 := 42.2
## Outer frame (rollers included) and the paper inside it, in stage coordinates.
const FRAME := Rect2(96.0, 200.0, 1040.0, 784.0)
const CELL := 6.0

const PAPER := Color(0.835, 0.735, 0.525)
const PAPER_HI := Color(0.93, 0.85, 0.65)
const PAPER_LO := Color(0.46, 0.33, 0.18)
const SEA := Color(0.50, 0.60, 0.585)
const SEA_DEEP := Color(0.22, 0.31, 0.35)
const MAP_INK := Color(0.15, 0.10, 0.065)
const RIVER := Color(0.27, 0.43, 0.50)
const RIVER_YELLOW := Color(0.66, 0.47, 0.13)

## Campaign places (lon, lat). A campaign may carry "geo": [lon, lat], which wins.
const GEO := {
	"yellow_turban": [115.0, 37.5], "hulao_gate": [112.9, 34.9], "guandu": [114.2, 34.6], "changban": [112.1, 31.4],
	"red_cliffs": [113.8, 29.7], "tong_gate": [110.3, 34.5], "hefei": [117.3, 31.9], "dingjun": [106.9, 33.1],
	"yiling": [110.8, 30.4], "wuzhang": [107.7, 34.3],
}

# ---------------------------------------------------------------- geography (lon, lat pairs)

## Coast, Korea to Vietnam. The sea is on the left of the direction of travel.
const COAST := [
	127.0, 37.6, 126.5, 37.65, 126.0, 37.6, 125.4, 37.55, 125.0, 37.75, 125.2, 38.15, 125.35, 38.55, 125.2, 38.95, 124.85, 39.5, 124.4, 39.9,
	124.0, 39.85, 123.4, 39.75, 122.8, 39.55, 122.4, 39.3, 122.0, 39.0, 121.6, 38.88, 121.25, 38.8, 121.1, 38.9,
	121.15, 39.25, 121.4, 39.6, 121.75, 39.85, 121.95, 40.15, 122.15, 40.45, 122.2, 40.7, 121.85, 40.9, 121.45, 40.95, 121.1, 40.85,
	120.8, 40.55, 120.45, 40.35, 120.15, 40.05, 119.75, 39.95, 119.45, 39.75, 119.3, 39.4, 118.95, 39.1, 118.5, 39.0, 118.05, 39.1,
	117.7, 39.05, 117.55, 38.7, 117.55, 38.4, 117.95, 38.3, 118.4, 38.2, 118.8, 38.1, 119.0, 37.85, 118.95, 37.4, 119.3, 37.2, 119.8, 37.2,
	120.1, 37.5, 120.4, 37.7, 120.8, 37.85, 121.2, 37.6, 121.6, 37.5, 122.1, 37.5, 122.55, 37.4, 122.4, 37.1, 121.9, 36.9, 121.3, 36.85,
	120.85, 36.55, 120.5, 36.2, 120.2, 36.05, 119.85, 35.95, 119.55, 35.55, 119.3, 35.1, 119.35, 34.75, 119.8, 34.4, 120.3, 34.05,
	120.6, 33.4, 120.95, 32.8, 121.4, 32.3, 121.9, 31.85, 121.95, 31.55, 121.85, 31.2, 121.9, 30.95, 121.6, 30.85, 121.3, 30.7, 121.0, 30.45,
	120.7, 30.35, 120.5, 30.3, 120.85, 30.15, 121.3, 30.25, 121.65, 30.0, 121.95, 29.85, 121.9, 29.5, 121.8, 29.15, 121.7, 28.7, 121.6, 28.25,
	121.2, 28.0, 120.75, 27.9, 120.6, 27.5, 120.45, 26.95, 120.2, 26.6, 119.9, 26.35, 119.7, 26.0, 119.6, 25.6, 119.4, 25.35, 119.1, 25.15,
	118.8, 24.9, 118.55, 24.6, 118.15, 24.4, 117.85, 24.05, 117.5, 23.7, 117.0, 23.45, 116.7, 23.3, 116.3, 22.95, 115.8, 22.75, 115.35, 22.75,
	114.9, 22.6, 114.5, 22.6, 114.2, 22.35, 113.95, 22.45, 113.75, 22.65, 113.6, 22.8, 113.45, 22.55, 113.55, 22.2, 113.2, 22.05, 112.9, 21.9,
	112.5, 21.85, 112.1, 21.7, 111.6, 21.5, 111.1, 21.45, 110.7, 21.3, 110.5, 21.0, 110.5, 20.6, 110.35, 20.3, 110.15, 20.25, 109.95, 20.5,
	109.9, 20.95, 109.8, 21.3, 109.65, 21.5, 109.35, 21.5, 109.1, 21.45, 108.75, 21.6, 108.3, 21.55, 108.0, 21.5, 107.6, 21.4, 107.2, 21.0,
	106.8, 20.75, 106.55, 20.35, 106.2, 20.0, 105.9, 19.8, 105.6, 19.4,
]
## Closing points far outside the window (land side and sea side).
const LAND_CLOSE := [100.0, 10.0, 90.0, 10.0, 90.0, 50.0, 135.0, 50.0, 135.0, 37.6]
const SEA_CLOSE := [105.6, 12.0, 135.0, 12.0, 135.0, 37.6]

## Islands: closed polygons. Taiwan, Chongming, Hainan (north), Jeju.
const ISLANDS := [
	[121.5, 25.2, 121.95, 24.7, 121.8, 24.0, 121.45, 23.2, 120.85, 21.95, 120.2, 22.7, 120.1, 23.5, 120.65, 24.4, 121.0, 25.0],
	[121.2, 31.65, 121.6, 31.78, 121.95, 31.65, 121.8, 31.45, 121.4, 31.45],
	[108.7, 19.7, 109.1, 19.95, 109.6, 20.0, 110.1, 20.1, 110.5, 20.0, 110.95, 19.9, 111.0, 19.4, 108.7, 19.3],
	[126.2, 33.35, 126.55, 33.55, 126.9, 33.45, 126.75, 33.2, 126.35, 33.2],
]

## Rivers: [kind, width, lon, lat, ...]. kind 0 Yellow River, 1 great river, 2 river, 3 canal.
const RIVERS := [
	[0, 5.6, 98.4, 34.9, 99.5, 34.4, 100.6, 33.8, 101.6, 33.4, 102.3, 33.7, 102.1, 34.3, 101.7, 34.9, 101.5, 35.5, 101.8, 35.95, 102.6, 35.9,
		103.4, 36.0, 104.0, 36.2, 104.6, 36.6, 105.2, 37.4, 105.9, 37.9, 106.4, 38.5, 106.8, 39.2, 106.9, 39.8, 107.3, 40.6, 108.2, 40.85,
		109.2, 40.7, 110.0, 40.55, 111.0, 40.35, 111.3, 39.8, 111.1, 39.2, 110.8, 38.6, 110.6, 38.0, 110.55, 37.2, 110.5, 36.4, 110.45, 35.7,
		110.4, 35.0, 110.35, 34.6, 111.1, 34.75, 112.0, 34.85, 112.9, 34.95, 113.7, 35.0, 114.4, 35.2, 115.1, 35.75, 115.9, 36.35, 116.7, 36.7,
		117.4, 37.0, 118.2, 37.35, 118.95, 37.8],
	[1, 6.4, 98.5, 32.0, 98.9, 30.5, 99.0, 28.9, 99.5, 27.6, 100.2, 26.85, 101.0, 26.9, 101.7, 26.6, 102.6, 26.6, 103.2, 27.0, 103.8, 28.0,
		104.4, 28.7, 104.65, 28.8, 105.4, 28.85, 106.0, 29.3, 106.55, 29.55, 107.4, 29.75, 108.0, 30.3, 108.4, 30.8, 109.0, 30.95, 109.5, 31.0,
		110.0, 31.05, 110.5, 30.95, 111.0, 30.75, 111.3, 30.7, 111.7, 30.5, 112.2, 30.3, 112.6, 29.85, 113.1, 29.4, 113.6, 29.7, 114.0, 30.2,
		114.3, 30.55, 114.9, 30.2, 115.4, 29.9, 116.0, 29.7, 116.6, 30.0, 117.05, 30.5, 117.8, 30.9, 118.35, 31.35, 118.8, 32.0, 119.4, 32.2,
		120.0, 32.0, 120.8, 31.85, 121.3, 31.8, 121.9, 31.65],
	[2, 3.0, 106.3, 33.1, 107.0, 33.1, 108.0, 33.0, 109.0, 32.7, 109.9, 32.7, 110.8, 32.8, 111.4, 32.6, 111.8, 32.3, 112.1, 32.05, 112.35, 31.6,
		112.7, 31.2, 113.3, 30.8, 113.9, 30.65, 114.3, 30.58],
	[2, 3.0, 104.0, 35.0, 105.0, 34.8, 105.7, 34.55, 106.5, 34.4, 107.1, 34.4, 108.0, 34.3, 108.7, 34.3, 109.5, 34.45, 110.3, 34.6],
	[2, 2.2, 110.8, 34.1, 111.6, 34.4, 112.4, 34.6, 113.0, 34.8],
	[2, 2.6, 111.6, 39.3, 112.0, 38.6, 112.5, 37.9, 112.2, 37.2, 111.7, 36.6, 111.5, 36.0, 111.0, 35.6, 110.7, 35.55],
	[2, 3.4, 113.2, 32.5, 114.1, 32.3, 115.0, 32.5, 115.8, 32.7, 116.6, 33.0, 117.4, 33.0, 118.0, 33.2, 118.5, 33.3, 119.0, 33.5, 119.6, 33.85, 120.2, 34.1],
	[3, 2.0, 113.9, 34.9, 114.4, 34.75, 115.0, 34.4, 116.0, 33.9, 117.0, 33.5, 117.4, 33.1],
	[2, 2.4, 103.6, 31.2, 103.7, 30.2, 103.9, 29.6, 104.4, 29.0, 104.65, 28.8],
	[2, 2.6, 105.8, 32.5, 105.9, 31.7, 106.0, 30.8, 106.3, 30.1, 106.5, 29.6],
	[2, 2.4, 105.0, 26.5, 106.0, 27.0, 106.9, 27.6, 107.4, 28.6, 107.4, 29.7],
	[2, 3.0, 110.6, 25.7, 111.5, 26.1, 112.3, 26.7, 112.8, 27.3, 112.95, 28.0, 112.85, 28.8],
	[2, 2.2, 109.8, 27.4, 110.7, 28.5, 111.7, 29.0, 112.5, 29.1],
	[2, 2.6, 114.6, 25.4, 115.0, 26.6, 115.4, 27.4, 115.9, 28.5, 116.05, 29.1],
	[2, 2.4, 117.2, 26.8, 117.8, 26.6, 118.5, 26.4, 119.0, 26.1, 119.65, 25.95],
	[2, 2.4, 118.4, 29.2, 119.4, 29.6, 119.9, 29.9, 120.35, 30.2],
	[2, 3.4, 105.0, 24.6, 106.5, 24.0, 108.0, 23.6, 109.4, 23.5, 110.5, 23.4, 111.3, 23.5, 112.2, 23.1, 112.9, 22.85, 113.5, 22.7],
	[2, 2.4, 121.8, 42.2, 122.5, 41.7, 122.7, 41.3, 122.4, 40.85],
	[2, 2.2, 116.4, 41.6, 117.5, 41.0, 118.5, 40.4, 119.0, 39.7, 119.3, 39.4],
	[2, 2.2, 113.4, 38.6, 114.2, 38.3, 115.2, 38.4, 116.4, 38.6, 117.3, 39.0],
	[2, 2.2, 113.3, 36.7, 114.0, 36.45, 115.0, 36.6, 115.9, 37.4, 116.6, 38.0, 117.4, 38.5],
]

const LAKES := [
	[112.7, 29.35, 113.0, 29.55, 113.25, 29.35, 113.15, 29.0, 112.9, 28.8, 112.6, 28.9, 112.5, 29.15],
	[116.0, 29.5, 116.3, 29.35, 116.35, 29.0, 116.1, 28.75, 115.9, 28.9, 115.95, 29.2],
	[119.9, 31.4, 120.2, 31.6, 120.55, 31.4, 120.4, 31.05, 120.0, 31.1],
	[117.35, 31.78, 117.72, 31.72, 117.8, 31.45, 117.45, 31.38],
	[118.3, 33.4, 118.7, 33.45, 118.75, 33.15, 118.4, 33.08],
	[116.7, 34.85, 117.0, 34.95, 117.1, 34.3, 116.8, 34.2],
	[115.9, 35.75, 116.3, 35.8, 116.35, 35.45, 115.95, 35.4],
	[102.6, 25.05, 102.85, 24.85, 102.75, 24.5, 102.55, 24.7],
	[99.7, 37.0, 100.1, 37.25, 100.65, 37.0, 100.4, 36.6, 99.9, 36.6],
]

## The Great Wall of Qin and Han, west to east.
const WALL := [
	103.8, 35.4, 105.0, 35.9, 106.3, 36.4, 107.4, 37.0, 108.5, 37.9, 109.4, 38.6, 110.4, 39.3, 111.2, 40.0, 110.2, 40.9, 111.5, 41.0,
	113.0, 41.4, 114.3, 41.4, 115.4, 41.3, 116.4, 41.6, 117.6, 41.4, 118.8, 41.9, 120.3, 42.15, 121.7, 42.0, 122.6, 41.6, 123.6, 41.4,
]

## Mountain ridges: [size, snow (1/0), lon, lat, ...]
const RIDGES := [
	[1.25, 0, 103.6, 33.7, 105.0, 33.8, 106.5, 33.85, 107.8, 34.0, 109.0, 33.95, 110.1, 34.1, 111.0, 34.0, 112.0, 33.7, 113.0, 33.35],
	[0.9, 0, 113.0, 33.35, 114.0, 32.8, 115.0, 31.95, 116.0, 31.3, 117.0, 31.05],
	[1.1, 0, 112.0, 35.2, 112.7, 36.0, 113.3, 36.9, 113.6, 37.8, 113.8, 38.7, 114.2, 39.5, 115.0, 40.1],
	[0.95, 0, 115.0, 40.35, 116.4, 40.65, 117.6, 40.75, 118.8, 40.85, 120.0, 40.7, 121.0, 41.0],
	[0.9, 0, 110.8, 36.8, 111.3, 37.5, 111.7, 38.4, 112.0, 39.1],
	[0.85, 0, 108.0, 41.0, 109.5, 41.15, 111.0, 41.05, 112.5, 41.25, 114.0, 41.4],
	[0.9, 0, 105.9, 37.9, 106.1, 38.6, 105.9, 39.2],
	[1.2, 1, 97.8, 38.9, 99.0, 38.6, 100.5, 38.2, 101.8, 37.8, 103.0, 37.3],
	[1.45, 1, 103.7, 33.5, 103.6, 32.5, 103.2, 31.6, 102.8, 30.8, 102.4, 30.2, 102.0, 29.0, 101.8, 27.9],
	[1.1, 0, 106.5, 32.3, 107.6, 32.0, 108.6, 31.7, 109.5, 31.4],
	[1.0, 0, 108.8, 31.2, 109.8, 31.0, 110.5, 31.2],
	[0.9, 0, 110.2, 32.2, 111.0, 32.3, 111.5, 31.5],
	[0.85, 0, 116.6, 36.1, 117.4, 36.2, 118.2, 35.7, 119.0, 35.6],
	[0.95, 0, 111.0, 25.6, 112.3, 25.5, 113.5, 25.3, 114.8, 25.3, 116.0, 25.0],
	[0.9, 0, 113.7, 27.8, 113.9, 26.9, 114.2, 26.0, 114.5, 25.4],
	[0.9, 0, 117.7, 27.6, 118.0, 26.8, 118.4, 26.0, 118.9, 25.2],
	[0.85, 0, 119.0, 29.0, 119.8, 28.3, 120.4, 27.5, 120.8, 26.9],
	[0.8, 0, 119.4, 30.3, 118.9, 29.6, 118.2, 29.3],
	[1.05, 0, 104.5, 27.0, 105.5, 26.6, 106.7, 26.4, 107.8, 26.0, 109.5, 26.1, 110.0, 26.0],
	[1.4, 1, 98.5, 33.5, 99.2, 32.0, 99.6, 30.5, 99.8, 29.0, 100.0, 27.5],
	[1.35, 1, 100.5, 36.0, 101.5, 34.8, 101.6, 33.5, 101.2, 32.0],
	[1.3, 1, 98.2, 36.2, 99.0, 35.2, 99.8, 34.6],
	[1.3, 1, 98.6, 25.5, 99.5, 24.6, 100.5, 23.8],
	[1.0, 0, 101.5, 25.8, 102.2, 24.2, 103.2, 23.4, 104.5, 23.0],
	[1.4, 1, 98.8, 31.2, 99.4, 30.2, 100.0, 29.6, 100.4, 28.6],
	[1.3, 1, 99.6, 35.2, 100.6, 34.2, 101.0, 33.0],
	[1.25, 1, 100.6, 32.2, 101.4, 31.0, 102.0, 30.0],
	[1.3, 1, 98.8, 28.0, 99.6, 27.0],
	[1.2, 1, 99.8, 38.6, 100.6, 37.4, 101.8, 36.6],
	[0.9, 0, 122.8, 40.7, 123.3, 40.2, 123.6, 39.95],
	[0.9, 0, 123.0, 41.9, 124.2, 41.4, 125.2, 40.9],
	[0.9, 0, 107.0, 22.6, 108.0, 22.0, 109.2, 22.3],
]

## Names of the provinces (zhou). [text, lon, lat, size, vertical (1/0)]
const ZHOU := [
	["幽州", 117.6, 40.0, 40, 0], ["冀州", 114.5, 37.9, 40, 0], ["并州", 111.9, 38.4, 36, 1], ["青州", 118.5, 36.5, 38, 0], ["兗州", 115.4, 35.5, 34, 0],
	["豫州", 113.7, 33.2, 38, 0], ["司隸", 110.9, 36.6, 32, 0], ["雍州", 105.2, 36.9, 34, 0], ["涼州", 101.9, 35.6, 36, 1], ["益州", 104.6, 29.4, 42, 0],
	["荊州", 111.4, 28.9, 42, 0], ["揚州", 118.0, 28.9, 42, 0], ["徐州", 119.0, 34.05, 30, 0], ["交州", 109.6, 23.1, 42, 0],
]
## Peoples and far lands, fainter and smaller.
const FAR := [
	["匈奴", 109.0, 41.7, 30], ["鮮卑", 116.0, 42.0, 28], ["烏桓", 121.0, 41.8, 26], ["羌", 99.6, 33.6, 30], ["南蠻", 103.8, 24.6, 30], ["山越", 117.5, 25.6, 26],
	["夷洲", 123.0, 24.0, 24],
]
## River names, written beside the river: [text, lon, lat, vertical]
const RIVER_NAMES := [["黃河", 107.5, 39.0, 1], ["長江", 108.9, 30.15, 0], ["漢水", 109.4, 32.3, 0], ["渭水", 105.9, 34.9, 0], ["淮水", 115.6, 33.1, 0], ["黃河", 116.55, 36.2, 0]]
## Seas. [text, lon, lat, size]
const SEAS := [["渤海", 119.9, 38.55, 26], ["黃海", 123.7, 35.2, 34], ["東海", 124.0, 29.0, 34], ["南海", 113.5, 20.6, 34]]
## Cities (names, not campaign places): [text, lon, lat, side (0 right, 1 left, 2 above, 3 below)]
const CITIES := [
	["長安", 108.95, 34.27, 3], ["洛陽", 112.45, 34.65, 1], ["許昌", 113.85, 34.05, 3], ["鄴", 114.4, 36.3, 0], ["成都", 104.05, 30.65, 3], ["建業", 118.8, 32.05, 0],
	["襄陽", 112.15, 32.05, 1], ["江陵", 112.2, 30.35, 3], ["壽春", 116.8, 32.6, 1], ["薊", 116.3, 39.9, 0], ["晉陽", 112.55, 37.85, 1], ["臨淄", 118.35, 36.8, 0],
	["長沙", 112.95, 28.2, 0], ["番禺", 113.3, 23.1, 3], ["會稽", 120.6, 30.0, 0], ["武威", 102.6, 37.9, 3], ["彭城", 117.2, 34.25, 3], ["柴桑", 116.0, 29.7, 2],
	["天水", 105.7, 34.6, 3], ["襄平", 123.2, 41.3, 3],
]

# ---------------------------------------------------------------- caches

## Where the caller's stage sits in the window. draw() puts every transform it changes back to this.
static var _origin := Vector2.ZERO
static var _built := false
static var _r := Rect2()
static var _land := PackedVector2Array()
static var _sea := PackedVector2Array()
static var _sea_cols := PackedColorArray()
static var _coast: Array = []
static var _ripples: Array = []
static var _islands: Array = []
static var _lakes: Array = []
static var _riv_pts: Array = []
static var _riv_w := PackedFloat32Array()
static var _riv_kind := PackedInt32Array()
static var _wall: Array = []
static var _towers := PackedVector2Array()
static var _mt: PackedFloat32Array = PackedFloat32Array()
static var _mt_g: Array = []
static var _tuft_lines: Array = []
static var _mt_cl := PackedColorArray()
static var _mt_cr := PackedColorArray()
static var _dots := PackedVector2Array()
static var _trees := PackedVector2Array()
static var _waves: Array = []
static var _grain_dark := PackedVector2Array()
static var _grain_light := PackedVector2Array()
static var _spots := PackedVector2Array()
static var _mask := PackedByteArray()
static var _mw := 0
static var _mh := 0

static func paper() -> Rect2:
	return Rect2(FRAME.position.x + 30.0, FRAME.position.y + 14.0, FRAME.size.x - 60.0, FRAME.size.y - 28.0)

static func _h(i: int, k: float) -> float:
	return fposmod(sin(i * 12.9898 + k * 78.233) * 43758.5453, 1.0)

## Stage position of lon / lat.
static func project(lon: float, lat: float) -> Vector2:
	var r := paper()
	return Vector2(r.position.x + (lon - LON0) / (LON1 - LON0) * r.size.x, r.position.y + (LAT1 - lat) / (LAT1 - LAT0) * r.size.y)

## Stage position of a campaign place. geo: the campaign's "geo" field (may be empty).
static func place(id: String, camp: Dictionary) -> Vector2:
	var g: Variant = camp.get("geo", null)
	if g is Array and (g as Array).size() >= 2:
		return project(float(g[0]), float(g[1]))
	var d: Array = GEO.get(id, [110.0, 33.0])
	return project(float(d[0]), float(d[1]))

static func is_land(p: Vector2) -> bool:
	ensure()
	var i := int((p.x - _r.position.x) / CELL)
	var j := int((p.y - _r.position.y) / CELL)
	if p.x < _r.position.x or p.y < _r.position.y or i >= _mw or j >= _mh:
		return false
	return _mask[j * _mw + i] == 1

# ---------------------------------------------------------------- geometry helpers

static func _geo(a: Array, from := 0) -> PackedVector2Array:
	var out := PackedVector2Array()
	var i := from
	while i + 1 < a.size():
		out.append(project(float(a[i]), float(a[i + 1])))
		i += 2
	return out

static func _cr(p0: Vector2, p1: Vector2, p2: Vector2, p3: Vector2, u: float) -> Vector2:
	var u2 := u * u
	var u3 := u2 * u
	return (p1 * 2.0 + (p2 - p0) * u + (p0 * 2.0 - p1 * 5.0 + p2 * 4.0 - p3) * u2 + (p1 * 3.0 - p0 - p2 * 3.0 + p3) * u3) * 0.5

## Catmull-Rom curve through pts with a hand-drawn wobble (wob pixels) along the normal.
static func _smooth(pts: PackedVector2Array, step: float, wob: float, sd: float, closed := false) -> PackedVector2Array:
	var n := pts.size()
	if n < 3:
		return pts
	var out := PackedVector2Array()
	var run := 0.0
	var cnt := n if closed else n - 1
	for i in cnt:
		var p1 := pts[i]
		var p2 := pts[(i + 1) % n]
		var p0 := pts[(i - 1 + n) % n] if (closed or i > 0) else p1 + (p1 - p2)
		var p3 := pts[(i + 2) % n] if (closed or i + 2 < n) else p2 + (p2 - p1)
		var seg := p1.distance_to(p2)
		var m := maxi(1, int(ceil(seg / step)))
		var nrm := (p2 - p1).normalized().orthogonal()
		for k in m:
			var u := float(k) / m
			var s := run + u * seg
			var w := wob * (sin(s * 0.23 + sd) * 0.55 + sin(s * 0.61 + sd * 2.1) * 0.3 + sin(s * 1.37 + sd * 3.3) * 0.15)
			var q := _cr(p0, p1, p2, p3, u)
			if (i > 0 or k > 0) or closed:
				out.append(q + nrm * w)
			else:
				out.append(q)
		run += seg
	if not closed:
		out.append(pts[n - 1])
	return out

static func _inside(a: Vector2, r: Rect2, e: int) -> bool:
	if e == 0:
		return a.x >= r.position.x
	if e == 1:
		return a.x <= r.end.x
	if e == 2:
		return a.y >= r.position.y
	return a.y <= r.end.y

static func _cut(a: Vector2, b: Vector2, r: Rect2, e: int) -> Vector2:
	var x := a.x
	var y := a.y
	if e < 2:
		x = r.position.x if e == 0 else r.end.x
		y = a.y + (b.y - a.y) * (x - a.x) / (b.x - a.x)
	else:
		y = r.position.y if e == 2 else r.end.y
		x = a.x + (b.x - a.x) * (y - a.y) / (b.y - a.y)
	return Vector2(x, y)

## Sutherland-Hodgman clip of a polygon to a rectangle.
static func _clip_poly(poly: PackedVector2Array, r: Rect2) -> PackedVector2Array:
	var cur := poly
	for e in 4:
		var nxt := PackedVector2Array()
		var n := cur.size()
		for i in n:
			var a := cur[i]
			var b := cur[(i + 1) % n]
			var ia := _inside(a, r, e)
			var ib := _inside(b, r, e)
			if ia:
				if not ib:
					nxt.append(_cut(a, b, r, e))
			elif ib:
				nxt.append(_cut(a, b, r, e))
			if ib:
				nxt.append(b)
		cur = nxt
	return cur

## Cuts a polyline to a rectangle. Returns an Array of PackedVector2Array pieces.
static func _clip_line(pts: PackedVector2Array, r: Rect2) -> Array:
	var out: Array = []
	var cur := PackedVector2Array()
	for i in range(pts.size() - 1):
		var a := pts[i]
		var b := pts[i + 1]
		var t0 := 0.0
		var t1 := 1.0
		var d := b - a
		var ok := true
		var ps := [-d.x, d.x, -d.y, d.y]
		var qs := [a.x - r.position.x, r.end.x - a.x, a.y - r.position.y, r.end.y - a.y]
		for k in 4:
			var pk: float = ps[k]
			var qk: float = qs[k]
			if absf(pk) < 0.000001:
				if qk < 0.0:
					ok = false
			else:
				var tt := qk / pk
				if pk < 0.0:
					t0 = maxf(t0, tt)
				else:
					t1 = minf(t1, tt)
		if not ok or t0 > t1:
			if cur.size() > 1:
				out.append(cur)
			cur = PackedVector2Array()
			continue
		var s0 := a + d * t0
		var s1 := a + d * t1
		if cur.size() == 0:
			cur.append(s0)
		elif cur[cur.size() - 1].distance_to(s0) > 0.05:
			if cur.size() > 1:
				out.append(cur)
			cur = PackedVector2Array()
			cur.append(s0)
		cur.append(s1)
	if cur.size() > 1:
		out.append(cur)
	return out

## Public clip helpers for other screens (battlefield plans): a polygon or a polyline cut to a rectangle.
static func cut_poly(poly: PackedVector2Array, r: Rect2) -> PackedVector2Array:
	return _clip_poly(poly, r)

static func cut_line(pts: PackedVector2Array, r: Rect2) -> Array:
	return _clip_line(pts, r)

static func _dedupe(p: PackedVector2Array) -> PackedVector2Array:
	var out := PackedVector2Array()
	for q in p:
		if out.size() == 0 or out[out.size() - 1].distance_to(q) > 0.3:
			out.append(q)
	return out

# ---------------------------------------------------------------- build (once)

static func ensure() -> void:
	if _built:
		return
	_built = true
	_r = paper()
	var coast := _dedupe(_smooth(_geo(COAST), 5.0, 1.0, 1.0))
	var land := PackedVector2Array(coast)
	land.append_array(_geo(LAND_CLOSE))
	_land = _clip_poly(land, _r)
	var sea := PackedVector2Array(coast)
	sea.append_array(_geo(SEA_CLOSE))
	_sea = _clip_poly(sea, _r)
	_coast = _clip_line(coast, _r)
	_build_mask()
	_build_sea_colors(coast)
	_build_ripples(coast)
	_build_islands()
	_build_water()
	_build_wall()
	_build_mountains()
	_build_marks()
	_build_paper()

static func _build_mask() -> void:
	_mw = int(ceil(_r.size.x / CELL))
	_mh = int(ceil(_r.size.y / CELL))
	_mask = PackedByteArray()
	_mask.resize(_mw * _mh)
	var n := _land.size()
	for j in _mh:
		var y := _r.position.y + (j + 0.5) * CELL
		var xs: Array = []
		for i in n:
			var a := _land[i]
			var b := _land[(i + 1) % n]
			if (a.y <= y) != (b.y <= y):
				xs.append(a.x + (y - a.y) * (b.x - a.x) / (b.y - a.y))
		xs.sort()
		var k := 0
		while k + 1 < xs.size():
			var c0 := maxi(0, int((float(xs[k]) - _r.position.x) / CELL))
			var c1 := mini(_mw - 1, int((float(xs[k + 1]) - _r.position.x) / CELL))
			for c in range(c0, c1 + 1):
				_mask[j * _mw + c] = 1
			k += 2

static func _build_sea_colors(coast: PackedVector2Array) -> void:
	var samples := PackedVector2Array()
	for i in range(0, coast.size(), 6):
		samples.append(coast[i])
	_sea_cols = PackedColorArray()
	for v in _sea:
		var dmin := 99999.0
		for s in samples:
			dmin = minf(dmin, v.distance_squared_to(s))
		var k := clampf(sqrt(dmin) / 300.0, 0.0, 1.0)
		_sea_cols.append(Color(SEA_DEEP.r, SEA_DEEP.g, SEA_DEEP.b, k * 0.5))

## Dashed ripple lines on the sea side of the coast.
static func _build_ripples(coast: PackedVector2Array) -> void:
	_ripples = []
	var n := coast.size()
	var ds := [7.0, 14.0, 24.0]
	for di in 3:
		var d: float = ds[di]
		var cur := PackedVector2Array()
		var on := 60.0 + 40.0 * _h(di, 1.0)
		var run := 0.0
		var drawing := true
		for i in range(1, n - 1):
			var tg := (coast[i + 1] - coast[i - 1]).normalized()
			var nrm := Vector2(tg.y, -tg.x)
			var q := coast[i] + nrm * d
			var ok := _r.has_point(q) and not is_land(q) and not is_land(coast[i] + nrm * d * 0.5)
			run += coast[i].distance_to(coast[i - 1])
			if ok and drawing:
				cur.append(q)
			if run > on or not ok:
				if cur.size() > 2:
					_ripples.append([cur, di])
				cur = PackedVector2Array()
				if drawing:
					drawing = false
					on = run + 30.0 + 40.0 * _h(i, 2.0 + di)
				else:
					drawing = true
					on = run + 60.0 + 90.0 * _h(i, 3.0 + di)
		if cur.size() > 2:
			_ripples.append([cur, di])

static func _build_islands() -> void:
	_islands = []
	for isl in ISLANDS:
		var poly := _clip_poly(_smooth(_geo(isl), 5.0, 0.8, 4.0, true), _r)
		if poly.size() > 2:
			_islands.append(poly)

static func _build_water() -> void:
	_riv_pts = []
	_riv_w = PackedFloat32Array()
	_riv_kind = PackedInt32Array()
	for rv in RIVERS:
		var kind := int(rv[0])
		var wd := float(rv[1])
		var pts := _smooth(_geo(rv, 2), 6.0, 0.8, 2.0 + kind)
		var pieces := _clip_line(pts, _r)
		for pc in pieces:
			var pp: PackedVector2Array = pc
			var step := 12
			var i := 0
			while i < pp.size() - 1:
				var j := mini(pp.size(), i + step + 1)
				var u := float(i) / maxf(1.0, pp.size() - 1.0)
				var w := wd * (0.55 + 0.6 * u) if kind <= 1 else wd
				_riv_pts.append(pp.slice(i, j))
				_riv_w.append(w)
				_riv_kind.append(kind)
				i += step
	_lakes = []
	for lk in LAKES:
		var poly := _smooth(_geo(lk), 4.0, 0.6, 3.0, true)
		_lakes.append(poly)

static func _build_wall() -> void:
	_wall = _clip_line(_smooth(_geo(WALL), 8.0, 1.6, 5.0), _r)
	_towers = PackedVector2Array()
	for pc in _wall:
		var pp: PackedVector2Array = pc
		var acc := 0.0
		for i in range(1, pp.size()):
			acc += pp[i].distance_to(pp[i - 1])
			if acc > 36.0:
				acc = 0.0
				_towers.append(pp[i])

## Mountain glyphs: x, y, width, height, seed, snow. Back to front (small y first).
static func _build_mountains() -> void:
	var recs: Array = []
	for rg in RIDGES:
		var sz := float(rg[0])
		var snow := float(rg[1])
		var path := _smooth(_geo(rg, 2), 4.0, 1.0, 7.0)
		var acc := 0.0
		var next := 0.0
		var idx := 0
		for i in range(1, path.size()):
			acc += path[i].distance_to(path[i - 1])
			if acc >= next:
				next = acc + (13.0 + 8.0 * _h(idx, 4.0)) * (0.55 + 0.45 * sz)
				var q := path[i] + Vector2((_h(idx, 5.0) - 0.5) * 9.0, (_h(idx, 6.0) - 0.5) * 9.0)
				idx += 1
				if not is_land(q) or not _r.grow(-16.0).has_point(q):
					continue
				var w := (24.0 + 12.0 * _h(idx, 7.0)) * sz
				var hh := w * (0.62 + 0.28 * _h(idx, 8.0))
				recs.append([int(q.y * 8.0) * 4096 + recs.size(), q.x, q.y, w, hh, _h(idx, 9.0), snow])
	var keys: Array = []
	for rc in recs:
		keys.append(int(rc[0]))
	keys.sort()
	_mt = PackedFloat32Array()
	for k in keys:
		var rc: Array = recs[int(k) % 4096]
		_mt.append(float(rc[1]))
		_mt.append(float(rc[2]))
		_mt.append(float(rc[3]))
		_mt.append(float(rc[4]))
		_mt.append(float(rc[5]))
		_mt.append(float(rc[6]))
	_mt_cl = PackedColorArray([Color(PAPER_HI.r, PAPER_HI.g, PAPER_HI.b, 0.0), Color(PAPER_HI.r, PAPER_HI.g, PAPER_HI.b, 0.62), Color(PAPER_HI.r, PAPER_HI.g, PAPER_HI.b, 0.62), Color(PAPER_HI.r, PAPER_HI.g, PAPER_HI.b, 0.0)])
	_mt_cr = PackedColorArray([Color(0.30, 0.21, 0.12, 0.0), Color(0.30, 0.21, 0.12, 0.62), Color(0.30, 0.21, 0.12, 0.62), Color(0.30, 0.21, 0.12, 0.0)])
	_mt_g = []
	for i in int(_mt.size() / 6.0):
		var o := i * 6
		_mt_g.append(_mountain_geo(_mt[o], _mt[o + 1], _mt[o + 2], _mt[o + 3], _mt[o + 4], _mt[o + 5] > 0.5))

## Grass tufts (steppe), desert dots, sea waves.
static func _build_marks() -> void:
	_tuft_lines = []
	_dots = PackedVector2Array()
	_trees = PackedVector2Array()
	_waves = []
	var gx := 0
	var y := _r.position.y + 10.0
	while y < _r.end.y - 10.0:
		var x := _r.position.x + 10.0
		gx += 1
		while x < _r.end.x - 10.0:
			gx += 1
			var p := Vector2(x + (_h(gx, 1.0) - 0.5) * 14.0, y + (_h(gx, 2.0) - 0.5) * 14.0)
			var lon := LON0 + (p.x - _r.position.x) / _r.size.x * (LON1 - LON0)
			var lat := LAT1 - (p.y - _r.position.y) / _r.size.y * (LAT1 - LAT0)
			if is_land(p):
				if lat > 38.6 and lon < 119.0 and lon > 102.5 and _h(gx, 3.0) < 0.55:
					_tuft_lines.append(PackedVector2Array([p + Vector2(-4, 0), p + Vector2(-2, -4), p + Vector2(0, 0), p + Vector2(2, -5), p + Vector2(4, -1)]))
				elif lat > 37.0 and lat < 41.2 and lon > 105.5 and lon < 110.8 and _h(gx, 4.0) < 0.5:
					_dots.append(p)
				elif lat > 36.5 and lon < 101.0 and _h(gx, 5.0) < 0.3:
					_dots.append(p)
				elif lat < 33.2 and lon > 103.0 and _h(gx, 6.0) < 0.2:
					_trees.append(p)
			x += 17.0
		y += 17.0
	var wy := _r.position.y + 20.0
	var wi := 0
	while wy < _r.end.y - 20.0:
		var wx := _r.position.x + 20.0
		while wx < _r.end.x - 20.0:
			wi += 1
			var p := Vector2(wx + (_h(wi, 11.0) - 0.5) * 44.0, wy + (_h(wi, 12.0) - 0.5) * 30.0)
			if not is_land(p) and not is_land(p + Vector2(18, 0)) and not is_land(p + Vector2(-18, 0)) and not is_land(p + Vector2(0, 14)) and not is_land(p + Vector2(0, -14)) and _h(wi, 13.0) < 0.75:
				var w := PackedVector2Array()
				var sc := 0.7 + 0.6 * _h(wi, 14.0)
				for k in 9:
					var u := float(k) / 8.0
					w.append(p + Vector2((u - 0.5) * 30.0 * sc, -sin(u * TAU * 1.5) * 2.6 * sc))
				_waves.append(w)
			wx += 54.0
		wy += 40.0

static func _build_paper() -> void:
	_grain_dark = PackedVector2Array()
	_grain_light = PackedVector2Array()
	_spots = PackedVector2Array()
	for i in 700:
		var p := Vector2(_r.position.x + _h(i, 21.0) * _r.size.x, _r.position.y + _h(i, 22.0) * _r.size.y)
		var a := (_h(i, 23.0) - 0.5) * 0.9
		var l := 8.0 + 34.0 * _h(i, 24.0) * _h(i, 24.0)
		var q := p + Vector2(cos(a), sin(a)) * l
		if i % 3 == 0:
			_grain_light.append(p)
			_grain_light.append(q)
		else:
			_grain_dark.append(p)
			_grain_dark.append(q)
	for i in 36:
		_spots.append(Vector2(_r.position.x + _h(i, 25.0) * _r.size.x, _r.position.y + _h(i, 26.0) * _r.size.y))

# ---------------------------------------------------------------- drawing

## Draws the whole map (everything except the frame and the compass plate) into rect paper().
static func draw(ci: CanvasItem, t: float, avoid: Array = [], origin := Vector2.ZERO) -> void:
	ensure()
	_origin = origin
	_draw_paper(ci)
	_draw_washes(ci)
	_draw_marks(ci)
	_draw_sea(ci, t)
	_draw_mountains(ci)
	_draw_water(ci)
	_draw_wall(ci)
	_draw_names(ci, avoid)
	_draw_grain(ci)

static func _draw_paper(ci: CanvasItem) -> void:
	ci.draw_rect(_r, PAPER)
	ci.draw_set_transform(_origin + _r.get_center(), 0.0, Vector2(1.0, _r.size.y / _r.size.x))
	UiStyle.glow(ci, Vector2.ZERO, _r.size.x * 0.5, Color(PAPER_HI.r, PAPER_HI.g, PAPER_HI.b, 0.55), 9)
	ci.draw_set_transform(_origin, 0.0, Vector2.ONE)

## Soft color washes for the lands. They may spill over the sea: the sea is drawn on top of them.
static func _draw_washes(ci: CanvasItem) -> void:
	# Tibetan plateau and the north-west: a brown-grey wash that fades to the east.
	var edge := [
		[103.0, 42.2], [104.0, 40.5], [102.6, 38.0], [102.4, 36.0], [102.9, 34.4], [102.2, 32.8], [101.6, 30.6], [102.0, 28.6], [101.4, 26.6], [102.4, 24.6], [103.0, 22.0], [103.0, 19.6],
	]
	var pts := PackedVector2Array()
	var cols := PackedColorArray()
	pts.append(_r.position)
	cols.append(Color(0.36, 0.28, 0.19, 0.50))
	for e in edge:
		pts.append(project(float(e[0]), float(e[1])))
		cols.append(Color(0.50, 0.40, 0.27, 0.0))
	pts.append(Vector2(_r.position.x, _r.end.y))
	cols.append(Color(0.36, 0.28, 0.19, 0.50))
	ci.draw_polygon(pts, cols)
	var blobs := [
		[108.6, 36.4, 3.0, 1.9, 0.86, 0.66, 0.26, 0.30], [115.2, 34.4, 3.6, 2.2, 0.92, 0.80, 0.52, 0.30], [105.0, 30.4, 1.9, 1.4, 0.50, 0.60, 0.30, 0.30],
		[115.2, 27.8, 3.6, 2.2, 0.50, 0.60, 0.30, 0.26], [111.0, 24.0, 3.2, 1.6, 0.46, 0.58, 0.30, 0.26], [106.5, 40.5, 3.5, 1.5, 0.86, 0.74, 0.44, 0.28],
		[120.5, 36.0, 2.2, 1.4, 0.55, 0.62, 0.32, 0.22], [116.0, 40.5, 4.0, 1.4, 0.80, 0.70, 0.42, 0.22], [105.0, 25.5, 3.0, 1.5, 0.56, 0.58, 0.34, 0.22],
	]
	for b in blobs:
		var c := project(float(b[0]), float(b[1]))
		var rx := float(b[2]) * _r.size.x / (LON1 - LON0)
		var ry := float(b[3]) * _r.size.y / (LAT1 - LAT0)
		ci.draw_set_transform(_origin + c, 0.0, Vector2(1.0, ry / rx))
		UiStyle.glow(ci, Vector2.ZERO, rx, Color(float(b[4]), float(b[5]), float(b[6]), float(b[7])), 7)
		ci.draw_set_transform(_origin, 0.0, Vector2.ONE)

static func _draw_marks(ci: CanvasItem) -> void:
	var tc := Color(0.40, 0.30, 0.14, 0.50)
	for tl in _tuft_lines:
		ci.draw_polyline(tl, tc, 1.2)
	for p in _dots:
		ci.draw_circle(p, 1.3, Color(0.42, 0.30, 0.14, 0.45))
	for p in _trees:
		ci.draw_line(p, p + Vector2(0, 5), Color(0.28, 0.18, 0.08, 0.6), 1.4)
		ci.draw_circle(p + Vector2(0, -1), 4.2, Color(0.30, 0.40, 0.20, 0.55))
		ci.draw_circle(p + Vector2(-1, -2), 2.6, Color(0.44, 0.54, 0.28, 0.5))

static func _draw_sea(ci: CanvasItem, _t: float) -> void:
	ci.draw_colored_polygon(_sea, SEA)
	ci.draw_polygon(_sea, _sea_cols)
	for w in _waves:
		ci.draw_polyline(w, Color(0.88, 0.94, 0.90, 0.30), 1.4)
	var ra := [0.34, 0.24, 0.15]
	for rp in _ripples:
		ci.draw_polyline(rp[0], Color(0.12, 0.22, 0.27, float(ra[int(rp[1])])), 1.3)
	var land_c := Color(0.80, 0.70, 0.50)
	for isl in _islands:
		ci.draw_colored_polygon(isl, land_c)
	for cs in _coast:
		ci.draw_polyline(cs, Color(0.16, 0.27, 0.30, 0.07), 24.0)
		ci.draw_polyline(cs, Color(0.16, 0.27, 0.30, 0.09), 14.0)
		ci.draw_polyline(cs, Color(0.16, 0.27, 0.30, 0.12), 7.0)
		ci.draw_polyline(cs, Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.88), 2.2)
	for isl in _islands:
		ci.draw_polyline(isl, Color(0.16, 0.27, 0.30, 0.16), 9.0)
		var lp := PackedVector2Array(isl)
		lp.append(isl[0])
		ci.draw_polyline(lp, Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.85), 1.8)

static func _draw_mountains(ci: CanvasItem) -> void:
	var ink := Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.74)
	var ink2 := Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.42)
	var ink3 := Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.34)
	var snow := Color(0.97, 0.95, 0.90, 0.88)
	for g in _mt_g:
		ci.draw_polygon(g[0], _mt_cl)
		ci.draw_polygon(g[1], _mt_cr)
		var sn: PackedVector2Array = g[2]
		if sn.size() > 2:
			ci.draw_colored_polygon(sn, snow)
		ci.draw_polyline(g[3], ink, float(g[4]))
		ci.draw_line(g[5][0], g[5][1], ink2, 1.0)
		ci.draw_multiline(g[6], ink3, 1.0)

## The cached shapes of one ink mountain: lit left face, dark right face, snow cap, brush outline, ridge line, hatch strokes.
static func _mountain_geo(x: float, y: float, w: float, h: float, k: float, snow: bool) -> Array:
	var lean := (k - 0.5) * w * 0.3
	var pk := Vector2(x + lean, y - h)
	var bl := Vector2(x - w * 0.5, y)
	var br := Vector2(x + w * 0.5, y + h * 0.03)
	var ls := Vector2(x - w * 0.2 + lean * 0.4, y - h * (0.50 + 0.12 * k))
	var rs := Vector2(x + w * 0.24 + lean * 0.4, y - h * (0.46 + 0.10 * (1.0 - k)))
	var md := Vector2(x + w * 0.06, y)
	var cap := PackedVector2Array()
	if snow:
		cap = PackedVector2Array([pk, pk + Vector2(-w * 0.15, h * 0.25), pk + Vector2(-w * 0.04, h * 0.18), pk + Vector2(w * 0.05, h * 0.29), pk + Vector2(w * 0.16, h * 0.22)])
	var hatch := PackedVector2Array()
	for j in 3:
		var a := pk.lerp(md, 0.28 + 0.2 * j)
		hatch.append(a)
		hatch.append(a + (rs.lerp(br, 0.35 + 0.25 * j) - a) * 0.5)
	return [PackedVector2Array([bl, ls, pk, md]), PackedVector2Array([md, pk, rs, br]), cap,
		PackedVector2Array([bl + Vector2(0, -h * 0.04), ls, pk, rs, br + Vector2(0, -h * 0.04)]), 1.0 + w * 0.028,
		[pk, md + Vector2(0, -h * 0.1)], hatch]

static func _draw_water(ci: CanvasItem) -> void:
	for lk in _lakes:
		ci.draw_colored_polygon(lk, Color(0.50, 0.65, 0.66, 0.95))
		var lp := PackedVector2Array(lk)
		lp.append(lk[0])
		ci.draw_polyline(lp, Color(0.14, 0.26, 0.30, 0.75), 1.6)
	for i in _riv_pts.size():
		var kind := _riv_kind[i]
		var col := RIVER_YELLOW if kind == 0 else RIVER
		var w := _riv_w[i]
		var pp: PackedVector2Array = _riv_pts[i]
		ci.draw_polyline(pp, Color(col.r, col.g, col.b, 0.14), w * 2.6)
		if kind == 3:
			ci.draw_polyline(pp, Color(0.30, 0.22, 0.12, 0.75), w * 0.8)
		else:
			ci.draw_polyline(pp, Color(col.r * 0.7, col.g * 0.7, col.b * 0.7, 0.95), w + 1.2)
			ci.draw_polyline(pp, Color(col.r, col.g, col.b, 1.0), w)
			ci.draw_polyline(pp, Color(1.0, 0.96, 0.8, 0.30), maxf(1.0, w * 0.3))

static func _draw_wall(ci: CanvasItem) -> void:
	for pc in _wall:
		var pp: PackedVector2Array = pc
		ci.draw_polyline(pp, Color(PAPER_HI.r, PAPER_HI.g, PAPER_HI.b, 0.55), 7.0)
		ci.draw_polyline(pp, Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.9), 3.4)
		ci.draw_polyline(pp, Color(0.72, 0.58, 0.36, 0.9), 1.4)
	for p in _towers:
		ci.draw_rect(Rect2(p - Vector2(4.5, 4.5), Vector2(9.0, 9.0)), Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.92))
		ci.draw_rect(Rect2(p - Vector2(2.5, 2.5), Vector2(5.0, 5.0)), Color(0.78, 0.64, 0.40))

## Letters one by one, spaced out, so no rotated text is needed.
static func _spaced(ci: CanvasItem, kind: String, s: String, c: Vector2, size: int, sp: float, vert: bool, col: Color) -> void:
	var n := s.length()
	for i in n:
		var o := (i - (n - 1) * 0.5) * sp
		var p := c + (Vector2(0.0, o) if vert else Vector2(o, 0.0))
		UiStyle.text(ci, kind, Vector2(p.x, p.y + size * 0.34), s.substr(i, 1), size, col, UiStyle.HALIGN_CENTER)

static func _draw_names(ci: CanvasItem, avoid: Array) -> void:
	if not UiStyle.has_cjk():
		return
	for z in ZHOU:
		var c := project(float(z[1]), float(z[2]))
		_spaced(ci, "title", String(z[0]), c, int(z[3]), float(z[3]) * 1.35, int(z[4]) == 1, Color(0.30, 0.20, 0.09, 0.34))
	for z in FAR:
		var c := project(float(z[1]), float(z[2]))
		_spaced(ci, "title", String(z[0]), c, int(z[3]), float(z[3]) * 1.2, false, Color(0.30, 0.20, 0.09, 0.30))
	for z in SEAS:
		var c := project(float(z[1]), float(z[2]))
		_spaced(ci, "title", String(z[0]), c, int(z[3]), float(z[3]) * 1.5, false, Color(0.92, 0.96, 0.92, 0.42))
	for z in RIVER_NAMES:
		var c := project(float(z[1]), float(z[2]))
		var n := String(z[0]).length()
		var vert := int(z[3]) == 1
		var rb := Rect2(c.x - 14.0, c.y - n * 12.0 - 4.0, 28.0, n * 24.0 + 8.0) if vert else Rect2(c.x - n * 12.0 - 4.0, c.y - 16.0, n * 24.0 + 8.0, 32.0)
		var rhide := false
		for a in avoid:
			if rb.intersects(a):
				rhide = true
		if not rhide:
			_spaced(ci, "title", String(z[0]), c, 20, 24.0, vert, Color(0.12, 0.30, 0.38, 0.78))
	for cty in CITIES:
		var c := project(float(cty[1]), float(cty[2]))
		var side := int(cty[3])
		var s := String(cty[0])
		var tw := UiStyle.text_w("title", s, 18)
		var lp := c + Vector2(8.0, 6.0)
		var al := UiStyle.HALIGN_LEFT
		var box := Rect2(c.x + 4.0, c.y - 14.0, tw + 6.0, 24.0)
		if side == 1:
			lp = c + Vector2(-8.0, 6.0)
			al = UiStyle.HALIGN_RIGHT
			box = Rect2(c.x - tw - 10.0, c.y - 14.0, tw + 6.0, 24.0)
		elif side == 2:
			lp = c + Vector2(0.0, -8.0)
			al = UiStyle.HALIGN_CENTER
			box = Rect2(c.x - tw * 0.5, c.y - 28.0, tw, 24.0)
		elif side == 3:
			lp = c + Vector2(0.0, 22.0)
			al = UiStyle.HALIGN_CENTER
			box = Rect2(c.x - tw * 0.5, c.y + 4.0, tw, 24.0)
		var hide := false
		for a in avoid:
			if box.grow(3.0).intersects(a) or (a as Rect2).has_point(c):
				hide = true
		if hide:
			continue
		ci.draw_circle(c, 3.6, Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.85))
		ci.draw_circle(c, 1.5, Color(0.88, 0.78, 0.56))
		UiStyle.text(ci, "title", lp, s, 18, Color(0.17, 0.10, 0.05, 0.86), al)

static func _draw_grain(ci: CanvasItem) -> void:
	ci.draw_multiline(_grain_dark, Color(0.25, 0.15, 0.05, 0.06), 1.0)
	ci.draw_multiline(_grain_light, Color(1.0, 0.95, 0.8, 0.07), 1.0)
	for p in _spots:
		UiStyle.glow(ci, p, 14.0 + 26.0 * _h(int(p.x), 1.0), Color(0.45, 0.30, 0.12, 0.07), 4)
	var d := Color(0.27, 0.15, 0.05)
	var e := 80.0
	var r := _r
	var c0 := Color(d.r, d.g, d.b, 0.55)
	var c1 := Color(d.r, d.g, d.b, 0.0)
	ci.draw_polygon(PackedVector2Array([r.position, Vector2(r.end.x, r.position.y), Vector2(r.end.x, r.position.y + e), Vector2(r.position.x, r.position.y + e)]), PackedColorArray([c0, c0, c1, c1]))
	ci.draw_polygon(PackedVector2Array([Vector2(r.position.x, r.end.y - e), Vector2(r.end.x, r.end.y - e), r.end, Vector2(r.position.x, r.end.y)]), PackedColorArray([c1, c1, c0, c0]))
	ci.draw_polygon(PackedVector2Array([r.position, Vector2(r.position.x + e, r.position.y), Vector2(r.position.x + e, r.end.y), Vector2(r.position.x, r.end.y)]), PackedColorArray([c0, c1, c1, c0]))
	ci.draw_polygon(PackedVector2Array([Vector2(r.end.x - e, r.position.y), Vector2(r.end.x, r.position.y), r.end, Vector2(r.end.x - e, r.end.y)]), PackedColorArray([c1, c0, c0, c1]))

# ---------------------------------------------------------------- frame and ornaments

## Bronze scroll frame: two rollers, two bars, a double line round the paper. Draw after the map and before the markers.
static func draw_frame(ci: CanvasItem) -> void:
	ensure()
	var f := FRAME
	var r := _r
	ci.draw_rect(Rect2(r.position - Vector2(2, 2), r.size + Vector2(4, 4)), Color(0.1, 0.05, 0.02, 0.9), false, 3.0)
	ci.draw_rect(r.grow(-5.0), Color(0.15, 0.10, 0.06, 0.55), false, 1.0)
	UiStyle.quad(ci, f.position.x + 20.0, f.position.y, f.size.x - 40.0, 14.0, 0.0, UiStyle.BRONZE_HI, UiStyle.BRONZE_MID)
	UiStyle.quad(ci, f.position.x + 20.0, f.end.y - 14.0, f.size.x - 40.0, 14.0, 0.0, UiStyle.BRONZE_MID, UiStyle.BRONZE_LO)
	ci.draw_line(Vector2(f.position.x + 20.0, f.position.y + 14.0), Vector2(f.end.x - 20.0, f.position.y + 14.0), Color(0.10, 0.05, 0.02, 0.9), 1.5)
	ci.draw_line(Vector2(f.position.x + 20.0, f.end.y - 14.0), Vector2(f.end.x - 20.0, f.end.y - 14.0), Color(0.10, 0.05, 0.02, 0.9), 1.5)
	_roller(ci, f.position.x)
	_roller(ci, f.end.x - 28.0)

static func _roller(ci: CanvasItem, x: float) -> void:
	var y0 := FRAME.position.y - 4.0
	var y1 := FRAME.end.y + 4.0
	var w := 28.0
	var dk := Color(0.18, 0.09, 0.03)
	var hi := Color(1.0, 0.86, 0.50)
	var md := Color(0.64, 0.42, 0.17)
	ci.draw_rect(Rect2(x + 5.0, y0 + 6.0, w, y1 - y0), Color(0, 0, 0, 0.35))
	var xa := x + w * 0.32
	ci.draw_polygon(PackedVector2Array([Vector2(x, y0), Vector2(xa, y0), Vector2(xa, y1), Vector2(x, y1)]), PackedColorArray([dk, hi, hi, dk]))
	ci.draw_polygon(PackedVector2Array([Vector2(xa, y0), Vector2(x + w, y0), Vector2(x + w, y1), Vector2(xa, y1)]), PackedColorArray([hi, dk, dk, hi]))
	ci.draw_line(Vector2(x + w * 0.62, y0), Vector2(x + w * 0.62, y1), Color(md.r, md.g, md.b, 0.5), 2.0)
	for band in [y0 + 46.0, y1 - 46.0, (y0 + y1) * 0.5]:
		ci.draw_rect(Rect2(x - 1.0, float(band) - 5.0, w + 2.0, 10.0), Color(0.25, 0.13, 0.05))
		ci.draw_rect(Rect2(x - 1.0, float(band) - 3.0, w + 2.0, 6.0), Color(0.86, 0.66, 0.33))
		ci.draw_line(Vector2(x - 1.0, float(band)), Vector2(x + w + 1.0, float(band)), Color(1.0, 0.92, 0.65, 0.7), 1.0)
	for cy in [y0, y1]:
		var c := Vector2(x + w * 0.5, float(cy))
		ci.draw_circle(c, 17.0, Color(0.12, 0.06, 0.02))
		ci.draw_circle(c, 15.0, Color(0.72, 0.48, 0.20))
		ci.draw_circle(c, 11.0, Color(0.95, 0.78, 0.42))
		ci.draw_circle(c, 6.0, Color(0.50, 0.30, 0.10))
		ci.draw_circle(c + Vector2(-2, -2), 2.5, Color(1.0, 0.95, 0.75, 0.85))

## Compass rose with the north mark in red. c is the center, r the radius of the ring.
static func draw_compass(ci: CanvasItem, c: Vector2, r: float) -> void:
	ci.draw_circle(c, r * 1.3, Color(PAPER_HI.r, PAPER_HI.g, PAPER_HI.b, 0.35))
	ci.draw_arc(c, r * 1.0, 0.0, TAU, 56, Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.8), 2.0)
	ci.draw_arc(c, r * 0.8, 0.0, TAU, 48, Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.45), 1.0)
	for i in 8:
		var a := -PI * 0.5 + i * PI * 0.25
		var long_pt := (i % 2) == 0
		var tip := c + Vector2(cos(a), sin(a)) * (r * (1.22 if long_pt else 0.82))
		var bl := c + Vector2(cos(a - 0.38), sin(a - 0.38)) * r * 0.2
		var br := c + Vector2(cos(a + 0.38), sin(a + 0.38)) * r * 0.2
		var north := i == 0
		ci.draw_colored_polygon(PackedVector2Array([bl, tip, c]), Color(0.62, 0.10, 0.06, 0.95) if north else Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.92))
		ci.draw_colored_polygon(PackedVector2Array([c, tip, br]), Color(0.94, 0.84, 0.62, 0.95) if not north else Color(0.88, 0.40, 0.25, 0.95))
		ci.draw_polyline(PackedVector2Array([bl, tip, br]), Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.9), 1.2)
	ci.draw_circle(c, r * 0.1, Color(0.80, 0.62, 0.30))
	if UiStyle.has_cjk():
		UiStyle.text(ci, "title", c + Vector2(0.0, -r * 1.3), "北", 24, Color(0.62, 0.10, 0.06), UiStyle.HALIGN_CENTER, -1.0, 2)
		UiStyle.text(ci, "title", c + Vector2(0.0, r * 1.32 + 20.0), "南", 20, Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.8), UiStyle.HALIGN_CENTER)
		UiStyle.text(ci, "title", c + Vector2(r * 1.36, 7.0), "東", 20, Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.8), UiStyle.HALIGN_LEFT)
		UiStyle.text(ci, "title", c + Vector2(-r * 1.36, 7.0), "西", 20, Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.8), UiStyle.HALIGN_RIGHT)

## Scale bar: 1000 li (about 415 km) at the latitude scale of the map. x, y is the left end.
static func draw_scale(ci: CanvasItem, x: float, y: float) -> void:
	var seg_len := 1000.0 * (_r.size.y / (LAT1 - LAT0)) / 267.4
	var seg := seg_len / 4.0
	for i in 4:
		var col := Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.9) if i % 2 == 0 else Color(0.93, 0.85, 0.66, 0.9)
		ci.draw_rect(Rect2(x + i * seg, y, seg, 7.0), col)
	ci.draw_rect(Rect2(x, y, seg_len, 7.0), Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.95), false, 1.4)
	for i in 5:
		ci.draw_line(Vector2(x + i * seg, y - 5.0), Vector2(x + i * seg, y), Color(MAP_INK.r, MAP_INK.g, MAP_INK.b, 0.95), 1.4)
	ci.draw_circle(Vector2(x - 8.0, y + 3.5), 3.0, Color(0.62, 0.10, 0.06))
	ci.draw_circle(Vector2(x + seg_len + 8.0, y + 3.5), 3.0, Color(0.62, 0.10, 0.06))
	var tx := x + seg_len * 0.5
	UiStyle.text(ci, "ui", Vector2(tx, y + 28.0), "1000 li" + ("  千里" if UiStyle.has_cjk() else ""), 18, Color(0.93, 0.96, 0.92, 0.85), UiStyle.HALIGN_CENTER)

## Small title plaque in a corner of the paper.
static func draw_plaque(ci: CanvasItem, p: Vector2) -> void:
	var r := Rect2(p, Vector2(260.0, 76.0))
	ci.draw_rect(Rect2(r.position + Vector2(4, 6), r.size), Color(0, 0, 0, 0.30))
	ci.draw_rect(r, Color(0.10, 0.05, 0.03, 0.86))
	ci.draw_rect(r, UiStyle.BRONZE_HI, false, 2.0)
	ci.draw_rect(r.grow(-5.0), Color(UiStyle.BRONZE_MID.r, UiStyle.BRONZE_MID.g, UiStyle.BRONZE_MID.b, 0.6), false, 1.0)
	if UiStyle.has_cjk():
		UiStyle.text(ci, "title", Vector2(r.position.x + 130.0, r.position.y + 38.0), "天下大勢", 32, UiStyle.GOLD, UiStyle.HALIGN_CENTER, 230.0, 2)
	UiStyle.text(ci, "ui", Vector2(r.position.x + 130.0, r.position.y + 62.0), "The Realm, AD 184 to 234", 19, UiStyle.PAPER_DIM, UiStyle.HALIGN_CENTER, 230.0)
