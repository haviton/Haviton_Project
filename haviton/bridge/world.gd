extends RefCounted
## Світ довкола рівня: земля з пагорбами до самого обрію, стежки, трава й квіти, гаї, хати під стріхою, тини,
## криниці, небо й світло. Спільне для гри (game.gd) і вікна «Карта»/«Сцена» (viewer.gd) — тож на карті видно те саме, що у грі.
## Цей файл створює й оновлює станція Haviton. Не змінюйте його вручну.

const Props = preload("res://haviton/props.gd")
const KIT := "res://haviton/kit/"
const MAX_PATHS := 16
const MAX_ZONES := 8
const FAR := 330.0

# біоми: два кольори трави, ґрунт стежки, які дерева, густота дерев / квітів, далекі поля
const BIOMES := {
	"village": {"a": Color(0.30, 0.47, 0.13), "b": Color(0.47, 0.60, 0.20), "trees": ["apple", "tree", "poplar", "birch"], "wood": 0.35, "flowers": 1.0, "fields": 1.0},
	"home": {"a": Color(0.31, 0.48, 0.13), "b": Color(0.50, 0.62, 0.21), "trees": ["apple", "apple", "tree"], "wood": 0.22, "flowers": 0.9, "fields": 1.0},
	"clearing": {"a": Color(0.32, 0.50, 0.14), "b": Color(0.52, 0.64, 0.22), "trees": ["birch", "tree"], "wood": 0.30, "flowers": 1.8, "fields": 0.5},
	"meadow": {"a": Color(0.34, 0.51, 0.14), "b": Color(0.55, 0.64, 0.22), "trees": ["birch", "tree"], "wood": 0.22, "flowers": 1.8, "fields": 1.0},
	"path": {"a": Color(0.31, 0.47, 0.13), "b": Color(0.48, 0.58, 0.20), "trees": ["birch", "tree", "poplar"], "wood": 0.5, "flowers": 1.1, "fields": 0.8},
	"forest": {"a": Color(0.16, 0.30, 0.09), "b": Color(0.29, 0.42, 0.13), "trees": ["tree", "pine", "birch", "pine", "tree"], "wood": 1.5, "flowers": 0.45, "fields": 0.0},
	"water": {"a": Color(0.25, 0.44, 0.17), "b": Color(0.41, 0.57, 0.24), "trees": ["willow", "birch", "willow"], "wood": 0.45, "flowers": 0.9, "fields": 0.5},
	"castle": {"a": Color(0.27, 0.42, 0.15), "b": Color(0.42, 0.53, 0.22), "trees": ["pine", "tree"], "wood": 0.6, "flowers": 0.5, "fields": 0.6},
	"sea": {"a": Color(0.86, 0.75, 0.52), "b": Color(0.93, 0.84, 0.63), "trees": ["palm", "palm", "palm"], "wood": 0.55, "flowers": 0.0, "fields": 0.0, "grass": 0.10, "bush": 0.5, "stone": 0.4, "dirt": Color(0.80, 0.68, 0.46), "gcol": Color(0.52, 0.58, 0.24)},
	"desert": {"a": Color(0.87, 0.66, 0.38), "b": Color(0.95, 0.78, 0.50), "trees": ["cactus", "cactus", "palm", "dead"], "wood": 0.22, "flowers": 0.0, "fields": 0.0, "grass": 0.03, "bush": 0.0, "stone": 0.8, "dirt": Color(0.78, 0.57, 0.34), "gcol": Color(0.62, 0.55, 0.28)},
	"jungle": {"a": Color(0.12, 0.34, 0.10), "b": Color(0.27, 0.50, 0.14), "trees": ["palm", "tree", "palm", "tree", "willow"], "wood": 1.5, "flowers": 1.2, "fields": 0.0, "bush": 2.2, "dirt": Color(0.42, 0.29, 0.17)},
	"swamp": {"a": Color(0.20, 0.26, 0.12), "b": Color(0.34, 0.38, 0.17), "trees": ["dead", "willow", "dead", "pine"], "wood": 0.9, "flowers": 0.15, "fields": 0.0, "dirt": Color(0.30, 0.25, 0.16)},
	"mountain": {"a": Color(0.31, 0.42, 0.19), "b": Color(0.50, 0.53, 0.33), "trees": ["pine", "pine", "birch"], "wood": 0.6, "flowers": 0.8, "fields": 0.0, "hills": 3.2, "stone": 3.0, "rocks": 1.0},
	"city": {"a": Color(0.30, 0.46, 0.17), "b": Color(0.42, 0.56, 0.23), "trees": ["tree", "poplar"], "wood": 0.10, "flowers": 0.5, "fields": 0.0, "grass": 0.6, "bush": 0.4, "stone": 0.0, "paved": 1.0, "hills": 0.35, "dirt": Color(0.27, 0.28, 0.31)},
	"cave": {"a": Color(0.23, 0.21, 0.26), "b": Color(0.35, 0.31, 0.37), "trees": ["stalagmite", "stalagmite", "crystal", "toadstool"], "wood": 1.1, "flowers": 0.0, "fields": 0.0, "grass": 0.0, "bush": 0.0, "stone": 2.0, "hills": 3.5, "rocks": 1.0, "dirt": Color(0.42, 0.37, 0.37), "far": ["stalagmite"]},
	"underwater": {"a": Color(0.62, 0.66, 0.50), "b": Color(0.78, 0.78, 0.58), "trees": ["seaweed", "coral", "seaweed", "coral2"], "wood": 1.3, "flowers": 0.0, "fields": 0.0, "grass": 0.12, "bush": 0.0, "stone": 1.6, "hills": 1.6, "dirt": Color(0.85, 0.80, 0.62), "gcol": Color(0.18, 0.48, 0.34), "far": ["seaweed"]},
	"space": {"a": Color(0.42, 0.41, 0.44), "b": Color(0.58, 0.56, 0.57), "trees": ["crystal", "moonrock", "moonrock"], "wood": 0.35, "flowers": 0.0, "fields": 0.0, "grass": 0.0, "bush": 0.0, "stone": 2.0, "hills": 1.5, "rocks": 1.0, "dirt": Color(0.33, 0.32, 0.36), "far": ["moonrock"]},
	"winter": {"a": Color(0.80, 0.85, 0.93), "b": Color(0.92, 0.94, 0.97), "trees": ["pine", "pine", "birch"], "wood": 0.8, "flowers": 0.0, "fields": 0.0},
}

const GROUND_SHADER := """shader_type spatial;
uniform float rocky = 0.0;
uniform float moss = 0.0;
uniform float peaks = 0.0;
uniform float wet = 0.0;
render_mode diffuse_burley, specular_schlick_ggx;
uniform sampler2D noise : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D detail_tex : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform float detail_on = 0.0;
uniform vec4 grass_a : source_color;
uniform vec4 grass_b : source_color;
uniform vec4 dirt : source_color = vec4(0.66, 0.52, 0.36, 1.0);
uniform vec4 wood_floor : source_color = vec4(0.27, 0.23, 0.11, 1.0);
uniform vec4 paths[16];
uniform float widths[16];
uniform int path_n = 0;
uniform vec4 zones[8];
uniform int zone_n = 0;
uniform vec4 zone_a[8] : source_color;
uniform vec4 zone_b[8] : source_color;
uniform float paved = 0.0;
uniform float stony = 1.0;
uniform float shore = 0.0;
uniform vec4 yards[8];
uniform int yard_n = 0;
uniform float fields = 0.0;
uniform vec4 play;
uniform float winter = 0.0;
varying vec3 wp;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	vec2 p = wp.xz;
	float far = length(p - clamp(p, play.xy, play.zw));
	vec3 n0 = texture(noise, p / 61.0).rgb;
	vec3 n1 = texture(noise, p / 9.7).rgb;
	vec3 n2 = texture(noise, p.yx / 2.3).rgb;
	float mixv = clamp((n0.r - 0.5) * 1.9 + (n1.r - 0.5) * 0.9 + 0.5, 0.0, 1.0);
	vec3 col = mix(grass_a.rgb, grass_b.rgb, mixv);
	float shade = 0.78 + 0.50 * (n2.g - 0.25) + 0.22 * (n1.g - 0.5);
	col *= mix(shade, 1.0, smoothstep(30.0, 130.0, far));
	if (detail_on > 0.5) {
		vec3 dt = texture(detail_tex, p / 3.0).rgb;
		col *= mix(1.0, 0.45 + 1.7 * dot(dt, vec3(0.33)), 0.6 * (1.0 - smoothstep(10.0, 40.0, far)));
	}
	for (int i = 0; i < zone_n; i++) {
		float zd = length(p - zones[i].xy) - zones[i].z;
		float zk = (1.0 - smoothstep(-3.0, 5.0, zd + (n1.r - 0.5) * 8.0));
		if (zone_a[i].a > 0.5) col = mix(col, mix(zone_a[i].rgb, zone_b[i].rgb, mixv) * shade, zk);
		if (zones[i].w > 0.5) col = mix(col, mix(wood_floor.rgb, grass_a.rgb * 0.62, clamp(n1.r * 1.5 - 0.1, 0.0, 1.0)) * (0.7 + 0.6 * n2.g), zk * 0.85);
	}
	// далекі поля: клапті жита, соняшнику й озимини
	vec2 q = mat2(vec2(0.83, 0.56), vec2(-0.56, 0.83)) * p / vec2(46.0, 74.0) + (n0.rg - 0.5) * 0.10;
	float h = fract(sin(dot(floor(q), vec2(12.98, 78.23))) * 43758.5);
	float fk = fields * smoothstep(46.0, 56.0, far + (n0.r - 0.5) * 24.0) * step(fract(h * 7.31), 0.68);
	vec3 fcol = h < 0.36 ? vec3(0.80, 0.60, 0.16) : (h < 0.55 ? vec3(0.86, 0.66, 0.07) : (h < 0.8 ? vec3(0.44, 0.56, 0.17) : vec3(0.40, 0.29, 0.15)));
	vec2 fe = abs(fract(q) - 0.5);
	float edge = smoothstep(0.485, 0.465, max(fe.x, fe.y));
	fcol *= 0.90 + 0.25 * n1.g;
	col = mix(col, fcol, fk * edge * 0.9);
	// стежки й витоптаний двір
	float d = 1e6;
	for (int i = 0; i < path_n; i++) {
		vec2 a = paths[i].xy; vec2 ab = paths[i].zw - a;
		float t = clamp(dot(p - a, ab) / max(dot(ab, ab), 0.0001), 0.0, 1.0);
		float along = (dot(p - a, ab) / max(length(ab), 0.01));
		vec2 side = vec2(-ab.y, ab.x) / max(length(ab), 0.01) * sin(along * 0.23) * 0.35;
		d = min(d, length(p - a - ab * t - side) - widths[i]);
	}
	for (int i = 0; i < yard_n; i++) {
		vec2 yq = abs(p - yards[i].xy) - yards[i].zw;
		d = min(d, length(max(yq, 0.0)) + min(max(yq.x, yq.y), 0.0) - 0.9);
	}
	float wob = (1.0 - paved) * ((n1.g - 0.5) * 0.75 + (n1.r - 0.5) * 0.6 + (n2.g - 0.5) * 0.35);
	float pk = 1.0 - smoothstep(-0.22, 0.20, d + wob);
	float rim = (1.0 - smoothstep(0.0, 1.3, d + wob)) * (1.0 - pk);
	vec3 dc = dirt.rgb * (0.74 + 0.42 * n2.g + 0.25 * (n1.r - 0.5));
	float stone = smoothstep(0.80, 0.90, texture(noise, p / 4.3).b) * step(0.5, n1.r);
	dc = mix(dc, vec3(0.56, 0.50, 0.42) * (0.75 + 0.5 * n2.g), stone * 0.6 * min(stony, 1.0));
	dc *= 1.0 - 0.20 * smoothstep(-0.9, -0.2, d);
	dc = mix(dc, grass_a.rgb * 0.9, 0.35 * smoothstep(0.62, 0.72, n1.g));
	col = mix(col, col * vec3(0.95, 0.86, 0.72), rim * 0.7);
	col = mix(col, mix(dc, vec3(0.78, 0.82, 0.90) * (0.85 + 0.2 * n2.g), winter * 0.6), pk);
	if (paved > 0.5) {                      // вулиця: асфальт, бордюр і тротуар із плит
		float walk = 1.0 - smoothstep(2.35, 2.45, d);
		vec2 tl = abs(fract(p / 0.9) - 0.5);
		float seam = smoothstep(0.47, 0.49, max(tl.x, tl.y));
		vec3 slab = vec3(0.60, 0.59, 0.57) * (0.86 + 0.3 * n2.g) * (1.0 - 0.28 * seam) * (0.94 + 0.12 * fract(sin(dot(floor(p / 0.9), vec2(12.9, 78.2))) * 4375.5));
		vec3 road = dirt.rgb * (0.86 + 0.3 * n2.g);
		col = mix(col, slab, walk);
		col = mix(col, vec3(0.74, 0.73, 0.70), 1.0 - smoothstep(0.10, 0.16, abs(d - 0.05)));
		col = mix(col, road, 1.0 - smoothstep(-0.10, -0.04, d));
	}
	if (shore > 0.5) col = mix(col, vec3(0.72, 0.60, 0.40) * (0.8 + 0.3 * n2.g), smoothstep(0.05, -0.5, wp.y));
	float steep = 1.0 - normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz).y;
	float rough = 0.95;
	float spec = 0.12;
	if (rocky > 0.01) {                     // схили, порізані водою: скеля, мох на ній, сніг угорі
		float face = smoothstep(0.10, 0.30, steep + (n1.r - 0.5) * 0.16) * step(1.0, far);
		vec3 rock = mix(vec3(0.34, 0.32, 0.31), vec3(0.55, 0.51, 0.45), n1.g) * (0.62 + 0.75 * texture(noise, vec2(p.x + p.y, wp.y * 3.0) / 11.0).g);
		col = mix(col, rock, face * min(rocky * 1.5, 1.0));
		float mk = smoothstep(0.62 - moss * 0.35, 0.72 - moss * 0.35, n0.g * 0.45 + n1.b * 0.55) * face * min(moss * 1.6, 1.0);
		col = mix(col, mix(grass_a.rgb * 0.8, vec3(0.30, 0.38, 0.10), 0.5) * (0.7 + 0.6 * n2.g), mk);
	}
	if (peaks > 0.01) {
		float line = mix(26.0, 5.0, peaks) + (n1.r - 0.5) * 7.0 + (n0.g - 0.5) * 6.0;
		float sk = smoothstep(line, line + 4.0, wp.y) * (1.0 - smoothstep(0.30, 0.55, steep));
		col = mix(col, vec3(0.90, 0.93, 0.98) * (0.86 + 0.2 * n2.g), sk);
	}
	if (wet > 0.01) {                       // після дощу: темніша земля, калюжі в заглибинах дороги
		float pud = smoothstep(0.62 - wet * 0.14, 0.70 - wet * 0.14, texture(noise, p / 17.0).g * 0.6 + n1.r * 0.3 + n2.g * 0.1) * (0.15 + 0.85 * pk) * (1.0 - smoothstep(0.02, 0.10, steep));
		col *= 1.0 - 0.28 * wet - 0.25 * pud;
		rough = mix(mix(0.95, 0.62, wet), 0.05, pud);
		spec = mix(0.12 + 0.25 * wet, 0.6, pud);
	}
	col = mix(col, vec3(0.46, 0.42, 0.35) * (0.7 + 0.6 * n1.g), smoothstep(0.32, 0.5, steep) * (1.0 - winter) * step(0.5, stony));
	ALBEDO = col;
	ROUGHNESS = rough;
	SPECULAR = spec;
	vec2 g = (n2.rg - 0.5) * mix(0.10, 0.34, pk) * (1.0 - smoothstep(5.0, 45.0, far)) * smoothstep(0.05, 0.5, rough);
	vec3 wn = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz + vec3(g.x, 0.0, g.y);
	NORMAL = normalize((VIEW_MATRIX * vec4(normalize(wn), 0.0)).xyz);
}
"""

const GRASS_SHADER := """shader_type spatial;
render_mode cull_disabled, diffuse_lambert_wrap, specular_disabled;
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform vec4 grass_a : source_color;
uniform vec4 grass_b : source_color;
uniform float gale = 1.0;
varying vec3 tone;
void vertex() {
	vec3 o = MODEL_MATRIX[3].xyz;
	float up = UV.y;
	float n0 = textureLod(noise, o.xz / 61.0, 0.0).r;
	float n1 = textureLod(noise, o.xz / 9.7, 0.0).r;
	float m = clamp((n0 - 0.5) * 1.9 + (n1 - 0.5) * 0.9 + 0.5, 0.0, 1.0);
	tone = mix(grass_a.rgb, grass_b.rgb, m) * mix(0.72, 1.42, up) * COLOR.rgb;
	tone.r += up * 0.05;
	float w = sin(TIME * 1.7 + o.x * 0.35 + o.z * 0.27) * 0.6 + sin(TIME * 3.1 + o.x * 1.3) * 0.25;
	vec3 wv = vec3(w, 0.0, w * 0.55) * up * up * 0.10 * gale;
	VERTEX += (inverse(mat3(MODEL_MATRIX)) * wv);
	NORMAL = normalize(inverse(mat3(MODEL_MATRIX)) * vec3(0.0, 1.0, 0.0));
}
void fragment() {
	if (!FRONT_FACING) NORMAL = -NORMAL;
	ALBEDO = tone;
	ROUGHNESS = 1.0;
	BACKLIGHT = tone * 0.35;
}
"""

const LEAF_SHADER := """shader_type spatial;
render_mode cull_disabled, diffuse_lambert_wrap, specular_schlick_ggx;
uniform sampler2D tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec4 tint : source_color = vec4(0.30, 0.46, 0.13, 1.0);
uniform float sway = 0.05;
uniform float gale = 1.0;
uniform float snow = 0.0;
varying vec3 tone;
varying float upw;
void vertex() {
	vec3 o = MODEL_MATRIX[3].xyz;
	float w = sin(TIME * 1.25 + o.x + VERTEX.y * 0.8) + 0.5 * sin(TIME * 2.9 + VERTEX.x * 2.0 + o.z);
	VERTEX.xz += vec2(w, w * 0.6) * sway * gale * COLOR.a;
	tone = COLOR.rgb * mix(vec3(1.0), INSTANCE_CUSTOM.rgb, step(0.01, INSTANCE_CUSTOM.a));
	upw = NORMAL.y;
}
void fragment() {
	vec4 t = texture(tex, UV);
	ALPHA = t.a;
	ALPHA_SCISSOR_THRESHOLD = 0.42;
	if (!FRONT_FACING) NORMAL = -NORMAL;
	vec3 c = tint.rgb * tone * (0.55 + 0.75 * t.r);
	c = mix(c, vec3(0.93, 0.95, 0.99) * (0.75 + 0.3 * t.r), snow * smoothstep(-0.1, 0.5, upw));
	ALBEDO = c;
	ROUGHNESS = 0.8;
	SPECULAR = 0.15;
	BACKLIGHT = c * 0.55;
}
"""

const STUFF_SHADER := """shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx, cull_disabled;
uniform sampler2D noise : repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec4 col : source_color;
uniform vec4 col2 : source_color;
uniform vec2 grain = vec2(1.0, 1.0);
uniform float amount = 0.5;
uniform float snow = 0.0;
uniform float low_line = -1.0;
uniform vec4 low_col : source_color = vec4(0.45, 0.32, 0.2, 1.0);
void fragment() {
	vec3 a = texture(noise, UV * grain).rgb;
	vec3 b = texture(noise, UV * grain * 0.23 + 0.3).rgb;
	float k = clamp(0.5 + (a.g - 0.5) * 1.6 + (b.r - 0.5) * 1.0, 0.0, 1.0);
	vec3 c = mix(col.rgb, col2.rgb, k * amount) * mix(vec3(1.0), COLOR.rgb, 1.0);
	float upy = (INV_VIEW_MATRIX * vec4(NORMAL * (FRONT_FACING ? 1.0 : -1.0), 0.0)).y;
	c = mix(c, vec3(0.93, 0.95, 0.99), snow * smoothstep(0.35, 0.6, upy + (a.g - 0.5) * 0.3));
	ALBEDO = c;
	ROUGHNESS = 0.92;
	SPECULAR = 0.12;
	if (!FRONT_FACING) NORMAL = -NORMAL;
}
"""

const WATER_SHADER := """shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform vec4 tint : source_color;
uniform vec2 half_size = vec2(5.0, 5.0);
uniform float wave = 0.0;                   // висота найбільшої хвилі, м
uniform vec4 calm = vec4(0.0);               // де грають: тут хвилі нижчі, щоб не заливали берег
uniform float span = 9.0;                   // її довжина, м
varying vec3 wp; varying vec3 lp; varying vec3 gn; varying float crest;
// Хвиля Герстнера: частинки води ходять по колу, тож гребінь гострий, а западина полога
vec3 gerstner(vec2 p, vec2 d, float len, float amp, float t, inout vec3 n, inout float top) {
	float k = 6.28318 / len;
	float f = k * dot(d, p) - sqrt(9.8 * k) * t;
	float q = 0.62;
	n.xz -= d * k * amp * cos(f);
	n.y -= q * k * amp * sin(f);
	top += sin(f) * amp;
	return vec3(d.x * q * amp * cos(f), amp * sin(f), d.y * q * amp * cos(f));
}
void vertex() {
	lp = VERTEX;
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	gn = vec3(0.0, 1.0, 0.0);
	crest = 0.0;
	if (wave > 0.001) {
		vec2 e0 = half_size - abs(VERTEX.xz);
		float dist = length((VIEW_MATRIX * vec4(wp, 1.0)).xyz);
		float a = wave * smoothstep(0.0, span * 0.35, min(e0.x, e0.y)) * (1.0 - smoothstep(90.0, 260.0, dist));
		if (calm.z > calm.x) a *= mix(0.32, 1.0, smoothstep(14.0, 70.0, length(wp.xz - clamp(wp.xz, calm.xy, calm.zw))));
		vec3 n = vec3(0.0, 1.0, 0.0);
		vec3 o = gerstner(wp.xz, normalize(vec2(1.0, 0.35)), span, a, TIME, n, crest);
		o += gerstner(wp.xz, normalize(vec2(0.6, -0.9)), span * 0.61, a * 0.5, TIME, n, crest);
		o += gerstner(wp.xz, normalize(vec2(-0.35, 1.0)), span * 0.37, a * 0.28, TIME, n, crest);
		VERTEX += o;
		gn = n;
		crest /= max(wave, 0.001);
	}
}
void fragment() {
	vec2 e = half_size - abs(lp.xz);
	float wmin = min(half_size.x, half_size.y);
	float shore = min(e.x, e.y) - min(0.3, wmin * 0.1) - texture(noise, wp.xz / 7.0).r * min(1.1, wmin * 0.45);
	if (shore < 0.0) discard;
	vec2 f1 = texture(noise, wp.xz / 5.0 + vec2(TIME * 0.018, TIME * 0.011)).rg - 0.5;
	vec2 f2 = texture(noise, wp.xz / 2.6 - vec2(TIME * 0.021, -TIME * 0.016)).rg - 0.5;
	float nearw = mix(0.05, 0.32, 1.0 - smoothstep(12.0, 90.0, length(VERTEX)));
	vec3 g0 = normalize(gn);
	vec3 wn = normalize(vec3(g0.x + (f1.x + f2.y) * nearw, g0.y, g0.z + (f1.y + f2.x) * nearw));
	NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
	float fr = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	float foam = smoothstep(0.42, 0.0, shore + (f2.x) * 0.5);
	foam = max(foam, smoothstep(0.95, 1.5, crest + (f1.x + f2.x) * 1.4) * smoothstep(0.12, 0.35, wave) * 0.8);
	ALBEDO = mix(mix(tint.rgb * 0.75, tint.rgb * 1.5 + 0.06, clamp(fr + max(crest, 0.0) * 0.12 * step(0.001, wave), 0.0, 1.0)), vec3(0.93, 0.96, 0.97), foam * 0.75);
	ALPHA = clamp(0.72 + smoothstep(0.0, 1.6, shore) * 0.24, 0.0, 1.0);
	ROUGHNESS = 0.06 + foam * 0.5;
	SPECULAR = 0.7;
}
"""

static var _tex := {}
static var _mats := {}
static var _meshes := {}


# ------------------------------------------------------------------ спільне: текстури, матеріали
static func tex(name: String) -> Texture2D:
	if _tex.has(name):
		return _tex[name]
	var img := Image.new()
	var data := FileAccess.get_file_as_bytes(KIT + name + ".bin")
	if data.is_empty() or img.load_png_from_buffer(data) != OK:
		img = Image.create(4, 4, false, Image.FORMAT_RGBA8)
		img.fill(Color(0.5, 0.5, 0.5, 1.0))
	if name in ["leaf", "needle"]:
		img.generate_mipmaps()
	else:
		img.generate_mipmaps()
	_tex[name] = ImageTexture.create_from_image(img)
	return _tex[name]


static func ready() -> bool:
	return FileAccess.file_exists(KIT + "noise.bin")


static func _shader_mat(code: String, params: Dictionary) -> ShaderMaterial:
	var key := "sh%d" % code.hash()
	if not _mats.has(key):
		var sh := Shader.new()
		sh.code = code
		_mats[key] = sh
	var m := ShaderMaterial.new()
	m.shader = _mats[key]
	for k in params:
		m.set_shader_parameter(k, params[k])
	return m


static func stuff(kind: String) -> ShaderMaterial:
	## Матеріали села: побілка, солома, дерево, лоза, камінь, глина.
	if _mats.has(kind):
		return _mats[kind]
	var d: Array = {
		"plaster": [Color(0.97, 0.95, 0.90), Color(0.84, 0.80, 0.72), Vector2(0.35, 0.35), 0.55],
		"clay": [Color(0.72, 0.50, 0.30), Color(0.55, 0.36, 0.20), Vector2(0.4, 0.4), 0.7],
		"thatch": [Color(0.84, 0.69, 0.42), Color(0.45, 0.33, 0.17), Vector2(1.9, 0.07), 1.0],
		"wood": [Color(0.55, 0.37, 0.21), Color(0.29, 0.18, 0.10), Vector2(1.6, 0.12), 0.95],
		"oldwood": [Color(0.60, 0.50, 0.39), Color(0.33, 0.25, 0.18), Vector2(1.6, 0.12), 0.95],
		"wicker": [Color(0.66, 0.48, 0.28), Color(0.33, 0.21, 0.11), Vector2(0.5, 2.4), 0.95],
		"blue": [Color(0.36, 0.55, 0.68), Color(0.25, 0.42, 0.56), Vector2(1.2, 0.2), 0.6],
		"stone": [Color(0.66, 0.63, 0.58), Color(0.38, 0.36, 0.33), Vector2(0.6, 0.6), 0.9],
		"pot": [Color(0.74, 0.38, 0.20), Color(0.52, 0.24, 0.12), Vector2(0.5, 0.5), 0.7],
		"bark": [Color(0.44, 0.32, 0.22), Color(0.20, 0.13, 0.08), Vector2(1.4, 0.25), 1.0],
		"rock": [Color(0.50, 0.46, 0.50), Color(0.26, 0.23, 0.28), Vector2(0.5, 0.5), 1.0],
		"moon": [Color(0.66, 0.65, 0.68), Color(0.38, 0.37, 0.41), Vector2(0.4, 0.4), 1.0],
		"palmbark": [Color(0.62, 0.48, 0.32), Color(0.36, 0.26, 0.16), Vector2(0.3, 3.2), 0.9],
		"deadwood": [Color(0.46, 0.41, 0.36), Color(0.24, 0.21, 0.19), Vector2(1.4, 0.25), 1.0],
		"metal": [Color(0.72, 0.75, 0.79), Color(0.55, 0.58, 0.63), Vector2(0.3, 0.3), 0.5],
		"birchbark": [Color(0.95, 0.94, 0.90), Color(0.16, 0.14, 0.13), Vector2(0.18, 1.5), 0.62],
	}.get(kind, [Color(0.6, 0.6, 0.6), Color(0.4, 0.4, 0.4), Vector2.ONE, 0.5])
	_mats[kind] = _shader_mat(STUFF_SHADER, {"snow": Props.snow, "noise": tex("noise"), "col": d[0], "col2": d[1], "grain": d[2], "amount": d[3]})
	return _mats[kind]


class Builder:
	## Збирає одну сітку з багатьох деталей (кожен матеріал — одна поверхня), щоб хата малювалась за кілька викликів.
	var tools := {}

	func st(mat: String) -> SurfaceTool:
		if not tools.has(mat):
			var s := SurfaceTool.new()
			s.begin(Mesh.PRIMITIVE_TRIANGLES)
			tools[mat] = s
		return tools[mat]

	func quad(mat: String, a: Vector3, b: Vector3, c: Vector3, d: Vector3, uv0: Vector2, uv1: Vector2, col := Color.WHITE, nrm := Vector3.ZERO) -> void:
		var s := st(mat)
		var n := nrm if nrm != Vector3.ZERO else (c - a).cross(b - a).normalized()
		var ps := [a, b, c, d]
		var us := [uv0, Vector2(uv1.x, uv0.y), uv1, Vector2(uv0.x, uv1.y)]
		for i in [0, 1, 2, 0, 2, 3]:
			s.set_normal(n)
			s.set_uv(us[i])
			s.set_color(col)
			s.add_vertex(ps[i])

	func box(mat: String, c: Vector3, sz: Vector3, col := Color.WHITE, basis := Basis.IDENTITY) -> void:
		var h := sz * 0.5
		for f in [[Vector3.RIGHT, Vector3.BACK, Vector3.UP], [Vector3.LEFT, Vector3.FORWARD, Vector3.UP], [Vector3.BACK, Vector3.LEFT, Vector3.UP],
				[Vector3.FORWARD, Vector3.RIGHT, Vector3.UP], [Vector3.UP, Vector3.RIGHT, Vector3.BACK], [Vector3.DOWN, Vector3.RIGHT, Vector3.FORWARD]]:
			var n: Vector3 = f[0]
			var u: Vector3 = f[1]
			var v: Vector3 = f[2]
			var o := n * absf(n.dot(h))
			var uu := u * absf(u.dot(h))
			var vv := v * absf(v.dot(h))
			var lu := uu.length() * 2.0
			var lv := vv.length() * 2.0
			var off := Vector2(c.x + c.z, c.y) * 0.7
			quad(mat, c + basis * (o - uu - vv), c + basis * (o + uu - vv), c + basis * (o + uu + vv), c + basis * (o - uu + vv),
				off, off + Vector2(lu, lv), col, basis * n)

	func tube(mat: String, a: Vector3, b: Vector3, ra: float, rb: float, seg := 7, col := Color.WHITE, cap := true) -> void:
		var ax := (b - a).normalized()
		var u := ax.cross(Vector3.UP if absf(ax.y) < 0.95 else Vector3.RIGHT).normalized()
		var v := ax.cross(u)
		var s := st(mat)
		var ln := a.distance_to(b)
		for i in seg:
			var a0 := TAU * i / seg
			var a1 := TAU * (i + 1) / seg
			var d0 := u * cos(a0) + v * sin(a0)
			var d1 := u * cos(a1) + v * sin(a1)
			var pts := [a + d0 * ra, b + d0 * rb, b + d1 * rb, a + d1 * ra]
			var ns := [d0, d0, d1, d1]
			var uvs := [Vector2(float(i) / seg, 0), Vector2(float(i) / seg, ln), Vector2(float(i + 1) / seg, ln), Vector2(float(i + 1) / seg, 0)]
			for k in [0, 1, 2, 0, 2, 3]:
				s.set_normal(ns[k])
				s.set_uv(uvs[k])
				s.set_color(col)
				s.add_vertex(pts[k])
			if not cap:
				continue
			s.set_normal(ax)
			for pt in [b, b + d1 * rb, b + d0 * rb]:
				s.set_uv(Vector2.ZERO)
				s.set_color(col)
				s.add_vertex(pt)

	func ball(mat: String, c: Vector3, r: Vector3, col := Color.WHITE, seg := 8, rings := 6) -> void:
		var s := st(mat)
		var at := func(i: int, j: int) -> Vector3:
			var th := PI * j / rings
			var ph := TAU * i / seg
			return Vector3(sin(th) * cos(ph), cos(th), sin(th) * sin(ph))
		for j in rings:
			for i in seg:
				var q := [at.call(i, j), at.call(i + 1, j), at.call(i + 1, j + 1), at.call(i, j + 1)]
				for k in [0, 1, 2, 0, 2, 3]:
					var n: Vector3 = q[k]
					s.set_normal((n / r).normalized())
					s.set_uv(Vector2(n.x + n.z, n.y))
					s.set_color(col)
					s.add_vertex(c + n * r)

	func done() -> ArrayMesh:
		var m := ArrayMesh.new()
		for k in tools:
			var s: SurfaceTool = tools[k]
			s.commit(m)
			m.surface_set_material(m.get_surface_count() - 1, _material(k))
		return m

	func _material(k: String) -> Material:
		if k == "glass":
			var g := StandardMaterial3D.new()
			g.albedo_color = Color(0.30, 0.46, 0.60)
			g.roughness = 0.12
			g.metallic_specular = 0.8
			g.emission_enabled = true
			g.emission = Color(0.95, 0.70, 0.35)
			g.emission_energy_multiplier = 0.10
			return g
		if k == "gem":
			var ge := StandardMaterial3D.new()
			ge.vertex_color_use_as_albedo = true
			ge.vertex_color_is_srgb = true
			ge.roughness = 0.15
			ge.emission_enabled = true
			ge.emission = Color(0.35, 0.55, 0.75)
			ge.emission_energy_multiplier = 0.55
			ge.metallic_specular = 0.8
			return ge
		if k == "fire":
			var fi := StandardMaterial3D.new()
			fi.albedo_color = Color(1.0, 0.55, 0.12)
			fi.emission_enabled = true
			fi.emission = Color(1.0, 0.45, 0.10)
			fi.emission_energy_multiplier = 2.2
			return fi
		if k == "paint":
			var p := StandardMaterial3D.new()
			p.vertex_color_use_as_albedo = true
			p.vertex_color_is_srgb = true
			p.roughness = 0.75
			return p
		return load("res://haviton/world.gd").stuff(k)


# ------------------------------------------------------------------ будівлі
static func house_mesh(size: Vector3, style: String) -> ArrayMesh:
	## Хата: білені стіни з призьбою, вікна з синіми віконницями, двері, комин і товста солом'яна стріха.
	## Центр у (0,0,0), низ — на −size.y/2, чоло (двері) дивиться в −Z.
	var key := "house%s%s" % [size, style]
	if _meshes.has(key):
		return _meshes[key]
	var b := Builder.new()
	var y0 := -size.y * 0.5
	var shed := style == "shed"
	var logs := style == "wood" or shed
	var wh := clampf(size.y * (0.50 if not shed else 0.56), 0.9, 3.4)
	var hx := size.x * 0.5
	var hz := size.z * 0.5
	if logs:
		var n := maxi(3, int(wh / 0.24))
		for i in n:
			var y := y0 + (i + 0.5) * wh / n
			var r := wh / n * 0.56
			var c := Color(1, 1, 1).darkened(0.12 * float(i % 2))
			for s in [-1.0, 1.0]:
				b.tube("oldwood" if shed else "wood", Vector3(-hx - 0.12, y, s * (hz - r)), Vector3(hx + 0.12, y, s * (hz - r)), r, r, 8, c)
				b.tube("oldwood" if shed else "wood", Vector3(s * (hx - r), y, -hz - 0.12), Vector3(s * (hx - r), y, hz + 0.12), r, r, 8, c)
	else:
		b.box("plaster", Vector3(0, y0 + wh * 0.5, 0), Vector3(size.x, wh, size.z))
		b.box("clay", Vector3(0, y0 + 0.17, 0), Vector3(size.x + 0.44, 0.34, size.z + 0.44))        # призьба
		b.box("blue", Vector3(0, y0 + 0.42, 0), Vector3(size.x + 0.03, 0.10, size.z + 0.03))
		for sx in [-1.0, 1.0]:
			for sz in [-1.0, 1.0]:
				b.tube("wood", Vector3(sx * (hx + 0.34), y0, sz * (hz + 0.34)), Vector3(sx * (hx + 0.34), y0 + wh + 0.05, sz * (hz + 0.34)), 0.06, 0.05)
	# двері й вікна на чільному боці, вікна — на решті
	var front := size.x
	var dw := clampf(front * 0.16, 0.6, 1.0) if not shed else clampf(front * 0.3, 0.45, 1.1)
	var dh := minf(wh * 0.80, 1.95)
	var door_x := 0.0 if front < 4.6 or shed else front * 0.08
	b.box("wood", Vector3(door_x, y0 + dh * 0.5 + 0.05, -hz - 0.03), Vector3(dw + 0.22, dh + 0.14, 0.12))
	for i in 4:
		b.box("blue" if not logs else "oldwood", Vector3(door_x + (i - 1.5) * dw / 4.0, y0 + dh * 0.5 + 0.03, -hz - 0.10), Vector3(dw / 4.0 - 0.015, dh, 0.06))
	b.ball("paint", Vector3(door_x + dw * 0.34, y0 + dh * 0.5, -hz - 0.16), Vector3.ONE * 0.04, Color(0.85, 0.7, 0.3))
	b.box("stone", Vector3(door_x, y0 + 0.08, -hz - 0.52), Vector3(dw + 0.5, 0.16, 0.6))
	if not shed:
		var spots := []
		var m := maxi(1, int((front * 0.5 - dw) / 1.7))
		for sx in [-1.0, 1.0]:
			for i in m:
				var x: float = door_x + sx * (dw * 0.5 + 0.95 + i * 1.75)
				if absf(x) < hx - 0.55:
					spots.append([Vector3(x, 0, -hz), 0.0])
		for sx in [-1.0, 1.0]:
			for i in maxi(1, int(size.z / 2.6)):
				spots.append([Vector3(sx * hx, 0, (i - (maxi(1, int(size.z / 2.6)) - 1) * 0.5) * 2.2), -sx * PI * 0.5])
		for i in maxi(1, int(size.x / 2.8)):
			spots.append([Vector3((i - (maxi(1, int(size.x / 2.8)) - 1) * 0.5) * 2.4, 0, hz), PI])
		for sp in spots:
			_window(b, sp[0] + Vector3(0, y0 + wh * 0.60, 0), sp[1], clampf(wh * 0.34, 0.45, 0.85), logs)
	# стріха: пласти соломи, що звисають, і коник із перехрещених жердин
	_thatch(b, Vector3(size.x, 0, size.z), y0 + wh - 0.10, size.y - wh + 0.10, 0.62 if not shed else 0.34, "thatch")
	if not shed:
		var cx := size.x * 0.22
		var top := y0 + size.y
		b.box("plaster", Vector3(cx, top + 0.05, 0.12), Vector3(0.56, 1.0, 0.56))
		b.box("clay", Vector3(cx, top + 0.58, 0.12), Vector3(0.72, 0.14, 0.72))
	var mesh := b.done()
	_meshes[key] = mesh
	return mesh


static func _window(b: Builder, at: Vector3, yaw: float, s: float, logs: bool) -> void:
	var r := Basis(Vector3.UP, yaw)
	var w := s * 0.86
	var put := func(mat: String, p: Vector3, sz: Vector3, col := Color.WHITE) -> void:
		b.box(mat, at + r * p, sz, col, r)
	put.call("glass", Vector3(0, 0, -0.02), Vector3(w, s, 0.06))
	var fr := "wood" if logs else "blue"
	for k in [-1.0, 1.0]:
		put.call(fr, Vector3(k * (w * 0.5 + 0.03), 0, -0.05), Vector3(0.08, s + 0.14, 0.10))
		put.call(fr, Vector3(0, k * (s * 0.5 + 0.03), -0.05), Vector3(w + 0.14, 0.08, 0.10))
		var sh: float = k * (w * 0.75 + 0.10)
		put.call("blue", Vector3(sh, 0, -0.05), Vector3(w * 0.46, s + 0.10, 0.05))
		for q in [[0.0, 0.0, Color(0.95, 0.80, 0.25)], [0.0, 0.085, Color(0.88, 0.20, 0.20)], [0.0, -0.085, Color(0.88, 0.20, 0.20)],
				[0.075, 0.0, Color(0.88, 0.20, 0.20)], [-0.075, 0.0, Color(0.88, 0.20, 0.20)], [0.0, 0.21, Color(0.95, 0.95, 0.9)], [0.0, -0.21, Color(0.95, 0.95, 0.9)]]:
			b.ball("paint", at + r * Vector3(sh + float(q[0]), float(q[1]) * s * 1.3, -0.08), Vector3(0.036, 0.036, 0.02), q[2], 6, 4)
	put.call("plaster", Vector3(0, 0, -0.06), Vector3(0.035, s, 0.04))
	put.call("plaster", Vector3(0, s * 0.12, -0.06), Vector3(w, 0.035, 0.04))
	put.call(fr, Vector3(0, -s * 0.5 - 0.10, -0.12), Vector3(w + 0.26, 0.06, 0.22))


static func _thatch(b: Builder, wall: Vector3, y: float, h: float, over: float, mat: String) -> void:
	## Чотирисхила стріха: кільця-пласти від карниза до гребеня; кожен пласт трохи нависає над нижчим.
	var long_x := wall.x >= wall.z
	var hx := wall.x * 0.5 + over
	var hz := wall.z * 0.5 + over
	var ridge := maxf(absf(hx - hz) + minf(hx, hz) * 0.18, 0.25)
	var seg := 72
	var outline := []
	for i in seg:                                   # заокруглений прямокутник
		var a := TAU * (i + 0.5) / seg
		var c := cos(a)
		var s := sin(a)
		var p := 0.30
		outline.append(Vector2(signf(c) * pow(absf(c), p) * hx, signf(s) * pow(absf(s), p) * hz))
	var layers := 7
	var prof := []                                  # [частка до гребеня, висота]
	for l in layers:
		var t0 := float(l) / layers
		var t1 := float(l + 1) / layers
		prof.append([t0 - (0.028 if l > 0 else 0.0), h * (pow(t0, 0.88)) + (0.07 if l > 0 else 0.0)])
		prof.append([t1, h * pow(t1, 0.88)])
	var s := b.st(mat)
	var at := func(i: int, t: float, yy: float) -> Vector3:
		var q: Vector2 = outline[i % seg]
		var c := Vector2(clampf(q.x, -ridge, ridge), 0.0) if long_x else Vector2(0.0, clampf(q.y, -ridge, ridge))
		var r := q.lerp(c, clampf(t, 0.0, 1.0) * 0.985)
		var jag := sin(i * 12.9898) * 0.035 * (1.0 - t)
		return Vector3(r.x, y + yy + jag, r.y)
	var rows := []
	for pr in prof:
		var row := []
		for i in seg + 1:
			row.append(at.call(i, pr[0], pr[1]))
		rows.append(row)
	var per := 0.0
	var us := [0.0]
	for i in seg:
		per += (outline[i] as Vector2).distance_to(outline[(i + 1) % seg])
		us.append(per)
	for j in rows.size() - 1:
		var dark0 := 0.62 if j % 2 == 0 and j > 0 else 1.0       # тінь під кожним пластом
		var dark := Color(1, 1, 1)
		for i in seg:
			var a: Vector3 = rows[j][i]
			var c2: Vector3 = rows[j][i + 1]
			var d: Vector3 = rows[j + 1][i + 1]
			var e: Vector3 = rows[j + 1][i]
			var n := (d - a).cross(c2 - a).normalized()
			if n.y < 0.0:
				n = -n
			var v0 := a.y * 1.0 + j * 0.37
			var v1 := v0 + a.distance_to(e)
			var lo := dark * (0.80 if j % 2 == 0 else 1.0)
			lo.a = 1.0
			var hi := dark * (1.08 if j % 2 == 0 else dark0)
			hi.a = 1.0
			for k in [[a, us[i], v0, lo], [c2, us[i + 1], v0, lo], [d, us[i + 1], v1, hi], [a, us[i], v0, lo], [d, us[i + 1], v1, hi], [e, us[i], v1, hi]]:
				s.set_normal(n)
				s.set_uv(Vector2(k[1], k[2]))
				s.set_color(k[3])
				s.add_vertex(k[0])
	# товстий край карниза і спід
	for i in seg:
		var a: Vector3 = rows[0][i]
		var c2: Vector3 = rows[0][i + 1]
		var ia := Vector3(a.x * 0.90, a.y - 0.20, a.z * 0.90)
		var ic := Vector3(c2.x * 0.90, c2.y - 0.20, c2.z * 0.90)
		var m := Vector3((a.x + c2.x) * 0.5, 0, (a.z + c2.z) * 0.5).normalized()
		b.quad(mat, ia, ic, c2, a, Vector2(us[i] * 3.0, 0), Vector2(us[i + 1] * 3.0, 0.1), Color(0.66, 0.60, 0.52), (m + Vector3.DOWN * 0.6).normalized())
		b.quad(mat, Vector3(0, a.y - 0.12, 0), Vector3(0, a.y - 0.12, 0), ic, ia, Vector2.ZERO, Vector2.ONE, Color(0.35, 0.30, 0.25), Vector3.DOWN)
	# гребінь
	var g0 := Vector3(-ridge, y + h, 0) if long_x else Vector3(0, y + h, -ridge)
	var g1 := -g0
	g1.y = g0.y
	b.tube(mat, g0 + Vector3(0, -0.05, 0) + (g0 - g1).normalized() * 0.18, g1 + Vector3(0, -0.05, 0) + (g1 - g0).normalized() * 0.18, 0.19, 0.19, 10, Color(0.86, 0.80, 0.70))
	var n_x := maxi(2, int(g0.distance_to(g1) / 0.7))
	var side := Vector3(0, 0, 1) if long_x else Vector3(1, 0, 0)
	for i in n_x + 1:
		var q := g0.lerp(g1, float(i) / n_x)
		for k in [-1.0, 1.0]:
			b.tube("oldwood", q + side * k * 0.42 + Vector3(0, -0.34, 0), q - side * k * 0.13 + Vector3(0, 0.30, 0), 0.035, 0.028, 5)


static func fence_mesh(variant: int) -> ArrayMesh:
	## Ланка плетеного тину завдовжки 1.5 м і заввишки 1: кілки й переплетена лоза; часом — глечик на кілку.
	var key := "fence%d" % variant
	if _meshes.has(key):
		return _meshes[key]
	var b := Builder.new()
	var rng := RandomNumberGenerator.new()
	rng.seed = 40 + variant
	var xs := [-0.75, -0.375, 0.0, 0.375]
	for i in xs.size():
		var top := rng.randf_range(1.0, 1.16)
		b.tube("bark", Vector3(xs[i], -0.05, 0), Vector3(xs[i] + rng.randf_range(-0.02, 0.02), top, rng.randf_range(-0.02, 0.02)), 0.035, 0.028, 6)
		if i == 0 and variant % 3 == 1:
			b.ball("pot", Vector3(xs[i], top + 0.02, 0), Vector3(0.105, 0.115, 0.105))
			b.tube("pot", Vector3(xs[i], top + 0.09, 0), Vector3(xs[i], top + 0.18, 0), 0.055, 0.075, 8)
	var rows := 10
	for j in rows:
		var y := 0.06 + j * 0.086
		var prev := Vector3.ZERO
		for i in 9:
			var x := -0.75 + 1.5 * i / 8.0
			var z := cos((x + 0.75) / 0.375 * PI) * 0.045 * (1.0 if j % 2 == 0 else -1.0)
			var p := Vector3(x, y + sin(x * 5.0 + j) * 0.010, z)
			if i > 0:
				b.tube("wicker", prev, p, 0.041, 0.041, 4, Color.WHITE.darkened(rng.randf_range(0.0, 0.22)), false)
			prev = p
	var mesh := b.done()
	_meshes[key] = mesh
	return mesh


static func make_fence(size: Vector3) -> Node3D:
	var root := Node3D.new()
	var along_x := size.x >= size.z
	var ln := maxf(size.x, size.z)
	var n := maxi(1, int(round(ln / 1.5)))
	for v in 3:
		var idx := []
		for i in n:
			if i % 3 == v:
				idx.append(i)
		if idx.is_empty():
			continue
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = fence_mesh(v)
		mm.instance_count = idx.size()
		for k in idx.size():
			var c = (idx[k] + 0.5) * ln / n - ln * 0.5
			var bs := Basis(Vector3.UP, 0.0 if along_x else PI * 0.5) * Basis.from_scale(Vector3(ln / n / 1.5, size.y, 1.0))
			mm.set_instance_transform(k, Transform3D(bs, Vector3(c if along_x else 0.0, -size.y * 0.5, 0.0 if along_x else c)))
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		root.add_child(mi)
	return root


static func well_mesh() -> ArrayMesh:
	## Криниця: зруб, двосхилий дашок під соломою, корба й відро. Висота 2.4, низ на −1.2.
	if _meshes.has("well"):
		return _meshes["well"]
	var b := Builder.new()
	var y := -1.2
	for j in 5:
		for s in [-1.0, 1.0]:
			var c := Color.WHITE.darkened(0.12 * (j % 2))
			b.tube("oldwood", Vector3(-0.72, y + 0.10 + j * 0.19, s * 0.55), Vector3(0.72, y + 0.10 + j * 0.19, s * 0.55), 0.10, 0.10, 8, c)
			b.tube("oldwood", Vector3(s * 0.55, y + 0.10 + j * 0.19, -0.72), Vector3(s * 0.55, y + 0.10 + j * 0.19, 0.72), 0.10, 0.10, 8, c)
	b.box("paint", Vector3(0, y + 0.72, 0), Vector3(1.0, 0.02, 1.0), Color(0.05, 0.12, 0.18))
	for s in [-1.0, 1.0]:
		b.tube("wood", Vector3(s * 0.64, y, 0), Vector3(s * 0.64, y + 2.05, 0), 0.07, 0.06)
	b.tube("oldwood", Vector3(-0.78, y + 1.5, 0), Vector3(0.78, y + 1.5, 0), 0.085, 0.085, 9)
	b.tube("wood", Vector3(0.80, y + 1.5, 0), Vector3(0.80, y + 1.22, 0), 0.025, 0.025, 5)
	b.tube("wood", Vector3(0.80, y + 1.22, 0), Vector3(1.0, y + 1.22, 0), 0.025, 0.025, 5)
	b.tube("bark", Vector3(0.05, y + 1.45, 0.05), Vector3(0.05, y + 1.18, 0.05), 0.014, 0.014, 4)
	b.tube("wood", Vector3(0.05, y + 0.92, 0.05), Vector3(0.05, y + 1.16, 0.05), 0.105, 0.135, 10)
	_thatch(b, Vector3(1.35, 0, 0.7), y + 1.90, 0.55, 0.26, "thatch")
	_meshes["well"] = b.done()
	return _meshes["well"]


static func gate_mesh() -> ArrayMesh:
	## Ворота з дашком: два стовпи, солом'яний гребінь і відчинені стулки. Ширина 2.6, висота 2.6, низ на −1.3.
	if _meshes.has("gate"):
		return _meshes["gate"]
	var b := Builder.new()
	for s in [-1.0, 1.0]:
		b.tube("wood", Vector3(s * 1.3, -1.35, 0), Vector3(s * 1.3, 0.80, 0), 0.13, 0.11, 9)
		b.ball("pot", Vector3(s * 1.62, -1.10, 0.1), Vector3(0.16, 0.18, 0.16))
		var yaw := Basis(Vector3.UP, s * 1.15)
		for i in 6:
			b.box("oldwood", Vector3(s * 1.3, -0.62 + 0.10 * absf(i - 2.5) * 0.3, 0) + yaw * Vector3(-s * (0.12 + i * 0.19), 0, 0), Vector3(0.17, 1.10, 0.05), Color.WHITE.darkened(0.08 * (i % 2)), yaw)
		for y in [-0.95, -0.30]:
			b.box("wood", Vector3(s * 1.3, y, 0) + yaw * Vector3(-s * 0.60, 0, 0.045), Vector3(1.16, 0.10, 0.05), Color.WHITE, yaw)
	b.tube("wood", Vector3(-1.62, 0.70, 0), Vector3(1.62, 0.70, 0), 0.10, 0.10, 8)
	_thatch(b, Vector3(3.0, 0, 0.35), 0.78, 0.50, 0.22, "thatch")
	_meshes["gate"] = b.done()
	return _meshes["gate"]


static func basket_mesh() -> ArrayMesh:
	## Плетений кошик під рушником (розмір 1, низ на −0.5).
	if _meshes.has("basket"):
		return _meshes["basket"]
	var b := Builder.new()
	for j in 7:
		var y := -0.46 + j * 0.085
		var r := 0.32 + j * 0.022
		for i in 14:
			var a0 := TAU * i / 14
			var a1 := TAU * (i + 1) / 14
			var k0 := 0.025 * (1.0 if (i + j) % 2 == 0 else -1.0)
			b.tube("wicker", Vector3(cos(a0) * (r + k0), y, sin(a0) * (r + k0)), Vector3(cos(a1) * (r - k0), y, sin(a1) * (r - k0)), 0.05, 0.05, 5, Color.WHITE.darkened(0.12 * (j % 2)))
	for i in 10:
		var a0 := PI * i / 10
		var a1 := PI * (i + 1) / 10
		b.tube("wicker", Vector3(cos(a0) * 0.44, 0.06 + sin(a0) * 0.44, 0), Vector3(cos(a1) * 0.44, 0.06 + sin(a1) * 0.44, 0), 0.035, 0.035, 5)
	b.ball("paint", Vector3(0, 0.05, 0), Vector3(0.40, 0.14, 0.40), Color(0.97, 0.95, 0.90), 12, 6)
	b.tube("paint", Vector3(-0.38, 0.10, -0.16), Vector3(0.38, 0.10, -0.16), 0.03, 0.03, 5, Color(0.82, 0.15, 0.15))
	b.tube("paint", Vector3(-0.38, 0.10, 0.16), Vector3(0.38, 0.10, 0.16), 0.03, 0.03, 5, Color(0.82, 0.15, 0.15))
	_meshes["basket"] = b.done()
	return _meshes["basket"]


static func make_building(shape: String, o: Dictionary, face: Vector3 = Vector3.ZERO) -> Node3D:
	## Хата, тин, криниця. face — куди дивляться двері (бік стежки чи героя).
	var size := Props.size_of(o)
	var root := Node3D.new()
	match shape:
		"fence":
			root.free()
			return make_fence(size)
		"gate":
			var gt := MeshInstance3D.new()
			gt.mesh = gate_mesh()
			var gw := maxf(size.x, size.z)
			gt.scale = Vector3(clampf(gw / 2.6, 0.8, 1.6), 1.0, 1.0)
			gt.position.y = 1.3 - size.y * 0.5
			if size.z > size.x * 1.3:
				gt.rotation.y = PI * 0.5
			root.add_child(gt)
		"basket":
			var bk := MeshInstance3D.new()
			bk.mesh = basket_mesh()
			bk.scale = Vector3.ONE * maxf(maxf(size.x, size.y), 0.4)
			bk.position.y = (bk.scale.y - size.y) * 0.5
			root.add_child(bk)
		"well":
			var w := MeshInstance3D.new()
			w.mesh = well_mesh()
			w.scale = Vector3.ONE * (size.y / 2.4)
			root.add_child(w)
		"house":
			var mi := MeshInstance3D.new()
			var yaw := 0.0
			var sz := size
			var d := face - Props.pos_of(o)
			if absf(d.x) * size.z > absf(d.z) * size.x:         # двері — на боці, що ближчий до стежки
				yaw = -PI * 0.5 if d.x > 0.0 else PI * 0.5
				sz = Vector3(size.z, size.y, size.x)
			elif d.z > 0.0:
				yaw = PI
			mi.mesh = house_mesh(sz, str(o.get("style", "khata")))
			mi.rotation.y = yaw
			root.add_child(mi)
	return root


# ------------------------------------------------------------------ дерева
const LEAVES := {"palm": Color(0.30, 0.50, 0.14), "cactus": Color(0.28, 0.48, 0.22), "dead": Color(0.4, 0.35, 0.3), "seaweed": Color(0.16, 0.46, 0.26), "coral": Color(0.9, 0.4, 0.35), "coral2": Color(0.8, 0.5, 0.7),
	"stalagmite": Color.GRAY, "crystal": Color(0.4, 0.8, 0.95), "toadstool": Color(0.7, 0.2, 0.2), "moonrock": Color.GRAY, "tree": Color(0.27, 0.45, 0.10), "apple": Color(0.31, 0.49, 0.13), "birch": Color(0.42, 0.56, 0.15), "poplar": Color(0.22, 0.40, 0.12),
	"willow": Color(0.40, 0.55, 0.20), "pine": Color(0.13, 0.30, 0.15), "bush": Color(0.27, 0.45, 0.12)}


static func tree_mesh(kind: String, variant: int, winter := false) -> ArrayMesh:
	## Дерево заввишки 1 (низ у 0): стовбур із гіллям і крона з гілочок-листя, освітлена як м'яка куля.
	var key := "%s%d%s" % [kind, variant, winter]
	if _meshes.has(key):
		return _meshes[key]
	var rng := RandomNumberGenerator.new()
	rng.seed = key.hash()
	var b := Builder.new()
	var leaf := SurfaceTool.new()
	leaf.begin(Mesh.PRIMITIVE_TRIANGLES)
	var card := func(c: Vector3, n: Vector3, up: Vector3, s: float, shade: float, flex: float) -> void:
		var r := up.cross(n)
		if r.length() < 0.01:
			r = Vector3.RIGHT
		r = r.normalized() * s
		var u := n.cross(r).normalized() * s
		var tone := Color(shade * rng.randf_range(0.9, 1.1), shade, shade * rng.randf_range(0.85, 1.05), flex)
		for q in [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]]:
			var p: Vector3 = c + r * q[0] + u * q[1]
			leaf.set_normal((n * 0.75 + (p - c) * 0.6 / s * 0.5 + Vector3.UP * 0.25).normalized())
			leaf.set_uv(Vector2(q[0] * 0.5 + 0.5, 0.5 - q[1] * 0.5))
			leaf.set_color(tone)
			leaf.add_vertex(p)
	var bark := "birchbark" if kind == "birch" else "bark"
	if kind in ["palm", "cactus", "dead", "seaweed", "coral", "coral2", "stalagmite", "crystal", "toadstool", "moonrock"]:
		var own := _odd_plant(b, leaf, kind, rng)
		var om := b.done()
		if own:
			leaf.commit(om)
			om.surface_set_material(om.get_surface_count() - 1, _shader_mat(LEAF_SHADER, {"tex": tex("needle"), "tint": LEAVES[kind], "sway": 0.03 if kind != "seaweed" else 0.09, "snow": 0.0}))
		_meshes[key] = om
		return om
	if kind == "pine":
		b.tube(bark, Vector3.ZERO, Vector3(0, 0.55, 0), 0.030, 0.016, 7)
		b.tube(bark, Vector3(0, 0.55, 0), Vector3(0, 0.94, 0), 0.016, 0.002, 5)
		var tiers := 11
		for t in tiers:
			var k := float(t) / (tiers - 1)
			var y := lerpf(0.17, 0.95, pow(k, 0.92))
			var rad := lerpf(0.235, 0.03, pow(k, 0.85)) * rng.randf_range(0.92, 1.08)
			var m := int(lerpf(11, 5, k))
			for i in m:
				var a := TAU * (i + rng.randf_range(-0.2, 0.2)) / m + t * 0.7
				var o := Vector3(cos(a), 0, sin(a))
				var tilt := o * 1.0 + Vector3.DOWN * lerpf(0.55, 0.25, k)
				var side := o.cross(Vector3.UP).normalized() * rad * 0.62
				var root := Vector3(0, y + rad * 0.30, 0) + o * rad * 0.04
				var tip := Vector3(0, y + rad * 0.30, 0) + tilt.normalized() * rad * 1.22
				var nn := (o * 0.8 + Vector3.UP * 0.75).normalized()
				var sh := lerpf(0.70, 1.18, k) * rng.randf_range(0.85, 1.12)
				for q in [[root - side * 0.9, 0, 0], [tip - side, 0, 1], [tip + side, 1, 1], [root - side * 0.9, 0, 0], [tip + side, 1, 1], [root + side * 0.9, 1, 0]]:
					leaf.set_normal(nn)
					leaf.set_uv(Vector2(q[1], q[2]))
					leaf.set_color(Color(sh * (0.72 if q[2] == 0 else 1.12), sh * (0.72 if q[2] == 0 else 1.12), sh * (0.72 if q[2] == 0 else 1.0), 0.4 * k))
					leaf.add_vertex(q[0])
	else:
		var blobs := []                                    # [центр, радіуси]
		var th := 0.30
		match kind:
			"poplar":
				th = 0.12
				for i in 6:
					var k := i / 5.0
					blobs.append([Vector3(rng.randf_range(-0.012, 0.012), 0.24 + 0.62 * k, 0), Vector3(0.088, 0.14, 0.088) * (1.0 - 0.55 * absf(k - 0.35))])
			"birch":
				th = 0.36
				for i in 7:
					var k := i / 6.0
					var a := i * 2.4
					var r := 0.10 * (1.0 - k * 0.8)
					blobs.append([Vector3(cos(a) * r, 0.42 + 0.46 * k, sin(a) * r), Vector3(0.135, 0.125, 0.135) * (1.0 - 0.42 * k)])
			"willow":
				th = 0.40
				for i in 7:
					var a := i * TAU / 6.0
					blobs.append([Vector3(cos(a) * 0.20, 0.70, sin(a) * 0.20) if i < 6 else Vector3(0, 0.82, 0), Vector3(0.17, 0.15, 0.17)])
			"bush":
				th = 0.0
				for i in 5:
					var a := i * TAU / 4.0 + variant
					blobs.append([Vector3(cos(a) * 0.30, 0.38, sin(a) * 0.30) if i < 4 else Vector3(0, 0.56, 0), Vector3(0.33, 0.36, 0.33)])
			_:
				var ap := kind == "apple"
				th = 0.26 if ap else 0.34
				var n := 8
				for i in n:
					var a := i * 2.4 + variant
					var k := float(i) / n
					var r := (0.24 if ap else 0.22) * sqrt(1.0 - k * 0.9)
					blobs.append([Vector3(cos(a) * r, (0.52 if ap else 0.56) + 0.27 * k, sin(a) * r), Vector3(0.20, 0.165, 0.20) * rng.randf_range(0.88, 1.12)])
		var c0 := Vector3.ZERO
		for q in blobs:
			c0 += q[0]
		c0 /= blobs.size()
		if kind != "bush":
			var tr: float = {"birch": 0.016, "poplar": 0.02, "apple": 0.034, "willow": 0.045}.get(kind, 0.036)
			var bend := Vector3(rng.randf_range(-0.03, 0.03), th, rng.randf_range(-0.03, 0.03))
			b.tube(bark, Vector3(0, -0.03, 0), Vector3(0, 0.05, 0), tr * 1.7, tr * 1.1, 9)
			b.tube(bark, Vector3(0, 0.05, 0), bend, tr * 1.1, tr * 0.85, 9)
			if kind in ["birch", "poplar"]:
				b.tube(bark, bend, Vector3(0, 0.86, 0), tr * 0.85, tr * 0.25, 7)
			for q in blobs:
				b.tube(bark, bend + Vector3(0, rng.randf_range(-0.05, 0.06), 0), (q[0] as Vector3) * Vector3(0.9, 0.97, 0.9), tr * 0.52, tr * 0.18, 4, Color.WHITE, false)
		var cards: int = {"bush": 20, "poplar": 22, "birch": 21, "willow": 20}.get(kind, 24)
		for q in blobs:
			var c: Vector3 = q[0]
			var r: Vector3 = q[1]
			for i in cards:
				var y := 1.0 - 2.0 * (i + 0.5) / cards
				var a := i * 2.39996 + rng.randf() * 0.5
				var rr := sqrt(maxf(0.0, 1.0 - y * y))
				var d := Vector3(cos(a) * rr, y, sin(a) * rr)
				var p := c + d * r * rng.randf_range(0.72, 1.0)
				var out := ((p - c0) * Vector3(1, 0.9, 1)).normalized()
				var depth := clampf((p.y - (c0.y - 0.20)) / 0.42, 0.0, 1.0)
				var sh := lerpf(0.50, 1.18, depth) * rng.randf_range(0.86, 1.12)
				card.call(p, (d * 0.55 + out * 0.6 + Vector3(rng.randf() - 0.5, rng.randf() - 0.5, rng.randf() - 0.5) * 0.7).normalized(),
					Vector3(rng.randf() - 0.5, rng.randf() - 0.2, rng.randf() - 0.5), r.x * rng.randf_range(0.46, 0.66), sh, clampf(p.y, 0.0, 1.0))
		if kind == "willow":                               # плакучі віти
			for i in 90:
				var a := rng.randf() * TAU
				var r0 := rng.randf_range(0.22, 0.38)
				var y0 := rng.randf_range(0.58, 0.76)
				var o := Vector3(cos(a), 0, sin(a))
				for k in 4:
					card.call(o * (r0 + 0.012 * k) + Vector3(0, y0 - k * 0.115, 0), o, Vector3.UP, 0.062, lerpf(1.1, 0.72, k / 3.0), 1.0 + k * 0.6)
		if kind == "apple" and not winter:
			for i in 26:
				var q: Array = blobs[rng.randi() % blobs.size()]
				var d := Vector3(rng.randf() - 0.5, rng.randf() - 0.65, rng.randf() - 0.5).normalized()
				b.ball("paint", q[0] + d * q[1] * 1.04, Vector3.ONE * 0.017, [Color(0.86, 0.14, 0.12), Color(0.93, 0.35, 0.15), Color(0.93, 0.70, 0.20)][i % 3], 6, 4)
		if kind == "bush" and variant == 1 and not winter:         # калина
			for i in 34:
				var q: Array = blobs[rng.randi() % blobs.size()]
				var d := Vector3(rng.randf() - 0.5, rng.randf() * 0.8, rng.randf() - 0.5).normalized()
				b.ball("paint", q[0] + d * q[1] * 1.05, Vector3(0.035, 0.03, 0.035), Color(0.84, 0.08, 0.10), 5, 4)
	var mesh := b.done()
	leaf.commit(mesh)
	mesh.surface_set_material(mesh.get_surface_count() - 1, _shader_mat(LEAF_SHADER, {"tex": tex("needle" if kind == "pine" else "leaf"),
		"tint": LEAVES.get(kind, LEAVES["tree"]), "sway": 0.02, "snow": 1.0 if winter else 0.0}))
	_meshes[key] = mesh
	return mesh


static func _odd_plant(b: Builder, leaf: SurfaceTool, kind: String, rng: RandomNumberGenerator) -> bool:
	## Рослини й каміння інших світів, заввишки 1. true — є ще й листя (картки).
	match kind:
		"palm":
			var top := Vector3(rng.randf_range(0.10, 0.20), 0.80, rng.randf_range(-0.08, 0.08))
			var prev := Vector3(0, -0.03, 0)
			for i in 8:
				var t := (i + 1) / 8.0
				var p := Vector3(top.x * t * t, 0.80 * t, top.z * t * t)
				b.tube("palmbark", prev, p, 0.034 - 0.014 * t + 0.004, 0.034 - 0.014 * t, 8, Color.WHITE, false)
				prev = p
			for i in 4:
				var a := i * 1.7
				b.ball("paint", top + Vector3(cos(a) * 0.035, -0.035, sin(a) * 0.035), Vector3.ONE * 0.024, Color(0.42, 0.27, 0.14), 7, 5)
			for i in 13:
				var a := TAU * i / 13.0 + rng.randf_range(-0.15, 0.15)
				var o := Vector3(cos(a), 0, sin(a))
				var s := Vector3(-sin(a), 0, cos(a))
				var ln := rng.randf_range(0.34, 0.43)
				var rise := rng.randf_range(0.05, 0.22)
				var pr := top
				var pw := 0.03
				for k in 5:
					var t := (k + 1) / 5.0
					var q := top + o * ln * t * (1.0 - 0.12 * t) + Vector3(0, rise * t * 1.6 - (0.42 + rise * 0.5) * t * t, 0)
					var w := [0.062, 0.078, 0.074, 0.054, 0.012][k] as float
					var n := s.cross(q - pr).normalized()
					if n.y < 0.0:
						n = -n
					for sd in [-1.0, 1.0]:                 # дві половинки листка — ледь складені дахом
						var e0: Vector3 = pr + s * sd * pw + Vector3(0, -pw * 0.45, 0)
						var e1: Vector3 = q + s * sd * w + Vector3(0, -w * 0.45, 0)
						for v in [[pr, 0.5, 0.18], [e0, 0.42, 0.18], [e1, 0.42, 0.24], [pr, 0.5, 0.18], [e1, 0.42, 0.24], [q, 0.5, 0.24]]:
							leaf.set_normal((n + s * sd * 0.4).normalized())
							leaf.set_uv(Vector2(0.5, 0.10))
							var c := lerpf(0.72, 1.35, t) * (0.9 if sd > 0.0 else 1.08)
							leaf.set_color(Color(c, c, c * 0.9, t))
							leaf.add_vertex(v[0])
					pr = q
					pw = w
			return true
		"cactus":
			var g := Color(0.30, 0.52, 0.25)
			var rib := func(p0: Vector3, p1: Vector3, r: float) -> void:
				b.tube("paint", p0, p1, r, r * 0.92, 10, g)
				b.ball("paint", p1, Vector3(r, r, r) * 0.95, g.lightened(0.05), 10, 6)
				for i in 8:
					var a := TAU * i / 8.0
					var ax := (p1 - p0).normalized()
					var u := ax.cross(Vector3.FORWARD if absf(ax.z) < 0.9 else Vector3.RIGHT).normalized()
					var d := u * cos(a) + ax.cross(u) * sin(a)
					b.tube("paint", p0 + d * r * 0.96, p1 + d * r * 0.88, r * 0.16, r * 0.14, 4, g.darkened(0.22), false)
			rib.call(Vector3.ZERO, Vector3(0, 0.88, 0), 0.105)
			for s in [-1.0, 1.0]:
				var y := rng.randf_range(0.34, 0.52)
				rib.call(Vector3(0, y, 0), Vector3(s * 0.25, y + 0.02, 0), 0.062)
				rib.call(Vector3(s * 0.25, y + 0.02, 0), Vector3(s * 0.27, y + rng.randf_range(0.18, 0.32), 0), 0.062)
			b.ball("paint", Vector3(0.02, 0.985, 0), Vector3(0.045, 0.03, 0.045), Color(0.95, 0.35, 0.50), 8, 5)
		"dead":
			var grow := func(f: Callable, p: Vector3, d: Vector3, ln: float, r: float, lv: int) -> void:
				var q := p + d * ln
				b.tube("deadwood", p, q, r, r * 0.62, 6 if lv < 2 else 4, Color.WHITE, false)
				if lv < 4:
					for i in (3 if lv == 0 else 2):
						var nd := (d + Vector3(rng.randf_range(-0.9, 0.9), rng.randf_range(-0.1, 0.5), rng.randf_range(-0.9, 0.9))).normalized()
						f.call(f, q, nd, ln * rng.randf_range(0.58, 0.76), r * 0.58, lv + 1)
			grow.call(grow, Vector3(0, -0.03, 0), Vector3(0.06, 1, 0.03).normalized(), 0.36, 0.05, 0)
		"seaweed":
			for i in 9:
				var a := i * 2.4
				var o := Vector3(cos(a), 0, sin(a)) * rng.randf_range(0.03, 0.17)
				var h := rng.randf_range(0.55, 1.0)
				var d := Vector3(cos(a + 1.0), 0, sin(a + 1.0))
				var pr := o
				for k in 8:
					var t := (k + 1) / 8.0
					var q := o + Vector3(0, h * t, 0) + d * sin(t * 7.0 + i) * 0.045
					var w0 := 0.036 * (1.0 - (t - 0.125) * 0.7)
					var w1 := 0.036 * (1.0 - t * 0.7) * (0.2 if k == 7 else 1.0)
					var s := d.cross(Vector3.UP)
					for v in [[pr - s * w0, 0], [pr + s * w0, 0], [q + s * w1, 1], [pr - s * w0, 0], [q + s * w1, 1], [q - s * w1, 1]]:
						leaf.set_normal((d + Vector3.UP * 0.6).normalized())
						leaf.set_uv(Vector2(0.5, 0.10))
						var c := lerpf(0.55, 1.5, t)
						leaf.set_color(Color(c, c, c * 0.8, t))
						leaf.add_vertex(v[0])
					pr = q
			return true
		"coral", "coral2":
			var cols := [Color(0.93, 0.42, 0.36), Color(0.96, 0.62, 0.30), Color(0.88, 0.40, 0.62)] if kind == "coral" else [Color(0.62, 0.45, 0.85), Color(0.35, 0.72, 0.75), Color(0.95, 0.80, 0.45)]
			var col: Color = cols[rng.randi() % 3]
			var br := func(f: Callable, p: Vector3, d: Vector3, ln: float, r: float, lv: int) -> void:
				var q := p + d * ln
				b.tube("paint", p, q, r, r * 0.8, 6, col.lightened(0.07 * lv), false)
				b.ball("paint", q, Vector3.ONE * r * 0.92, col.lightened(0.07 * lv + 0.05), 6, 4)
				if lv < 3:
					for i in 3 if lv == 0 else 2:
						f.call(f, q, (d + Vector3(rng.randf_range(-0.9, 0.9), rng.randf_range(0.0, 0.6), rng.randf_range(-0.9, 0.9))).normalized(), ln * 0.72, r * 0.72, lv + 1)
			br.call(br, Vector3(0, -0.03, 0), Vector3.UP, 0.32, 0.075, 0)
		"stalagmite", "moonrock":
			var mat := "rock" if kind == "stalagmite" else "moon"
			for i in (5 if kind == "stalagmite" else 4):
				var a := i * 2.4 + rng.randf()
				var o := Vector3(cos(a), 0, sin(a)) * (0.0 if i == 0 else rng.randf_range(0.14, 0.26))
				if kind == "stalagmite":
					var h := 1.0 if i == 0 else rng.randf_range(0.25, 0.6)
					var pr := o + Vector3(0, -0.05, 0)
					var r := 0.15 * (0.6 + h * 0.4)
					for k in 5:
						var t := (k + 1) / 5.0
						var q := o + Vector3(rng.randf_range(-0.02, 0.02), h * t, rng.randf_range(-0.02, 0.02))
						var r1 := r * (0.70 if k < 4 else 0.1)
						b.tube(mat, pr, q, r, r1, 9, Color.WHITE.darkened(0.10 * (k % 2)), k == 4)
						pr = q
						r = r1
				else:
					var r := 0.42 if i == 0 else rng.randf_range(0.12, 0.24)
					b.ball(mat, o * 1.8 + Vector3(0, r * 0.45, 0), Vector3(r * 1.2, r * rng.randf_range(0.75, 1.15), r), Color.WHITE, 7, 5)
		"crystal":
			for i in 6:
				var a := i * 2.4
				var h := 0.92 if i == 0 else rng.randf_range(0.35, 0.7)
				var o := Vector3(cos(a), 0, sin(a)) * (0.0 if i == 0 else 0.13)
				var d := (Vector3.UP + Vector3(cos(a), 0, sin(a)) * (0.08 if i == 0 else 0.45)).normalized()
				var c := Color(0.45, 0.85, 1.0).lerp(Color(0.75, 0.50, 1.0), rng.randf())
				b.tube("gem", o, o + d * h * 0.8, 0.065, 0.07, 6, c, false)
				b.tube("gem", o + d * h * 0.8, o + d * h, 0.07, 0.004, 6, c.lightened(0.2), false)
			b.ball("rock", Vector3(0, 0, 0), Vector3(0.28, 0.10, 0.26), Color.WHITE, 9, 5)
		"toadstool":
			var c := [Color(0.80, 0.16, 0.14), Color(0.45, 0.35, 0.80), Color(0.25, 0.60, 0.65)][rng.randi() % 3] as Color
			for q in [[Vector3.ZERO, 0.80], [Vector3(0.28, 0, 0.12), 0.45], [Vector3(-0.22, 0, 0.2), 0.34]]:
				var p: Vector3 = q[0]
				var h: float = q[1]
				b.tube("paint", p, p + Vector3(0, h, 0), h * 0.13, h * 0.09, 9, Color(0.93, 0.90, 0.84))
				b.ball("paint", p + Vector3(0, h, 0), Vector3(h * 0.42, h * 0.26, h * 0.42), c, 14, 8)
				for k in 7:
					var a := TAU * k / 7.0
					b.ball("gem", p + Vector3(cos(a) * h * 0.27, h * 1.18, sin(a) * h * 0.27), Vector3.ONE * h * 0.05, Color(1.0, 0.95, 0.75), 6, 4)
	return false


static func make_tree(o: Dictionary, winter := false) -> Node3D:
	## Дерево чи кущ, який поставив агент: size.y — висота, центр — у середині висоти.
	var size := Props.size_of(o)
	var shape := str(o.get("shape", "tree"))
	var kind := str(o.get("species", "pine" if shape == "pine" else ("bush" if shape == "bush" else "tree")))
	if not LEAVES.has(kind):
		kind = "tree"
	var v := absi(str(o.get("id", "")).hash()) % 3
	var mi := MeshInstance3D.new()
	mi.mesh = tree_mesh(kind, v, winter)
	var wide := {"poplar": 0.22, "pine": 0.5, "birch": 0.5, "bush": 1.3, "palm": 0.8, "cactus": 0.7}.get(kind, 0.85) as float
	var h := size.y
	var sx := clampf(maxf(size.x, size.z) / maxf(h * wide, 0.01), 0.8, 1.35)
	mi.scale = Vector3(h * sx, h, h * sx)
	mi.rotation.y = float(absi(str(o.get("id", "")).hash()) % 628) * 0.01
	mi.position.y = -size.y * 0.5
	var root := Node3D.new()
	root.add_child(mi)
	return root


# ------------------------------------------------------------------ план рівня
static func plan(lv: Dictionary, objects: Array) -> Dictionary:
	## Що де: межі дії, стежки, двори хат, зайняті місця, зони й рельєф. З цього будується все довкола.
	var kind := str(lv.get("scatter", ""))
	if not BIOMES.has(kind):
		kind = "village"
	var look: Dictionary = lv.get("look", {}) if typeof(lv.get("look", null)) == TYPE_DICTIONARY else {}
	var base: Dictionary = BIOMES[kind].duplicate()          # кольори, які назвав ШІ для цього твору (червона планета тощо)
	if look.has("ground"):
		base["a"] = Color.from_string(str(look["ground"]), base["a"])
		base["b"] = Color.from_string(str(look.get("ground2", "")), (base["a"] as Color).lightened(0.16))
	if look.has("path"):
		base["dirt"] = Color.from_string(str(look["path"]), Color(0.66, 0.52, 0.36))
	var bounds := Rect2()
	var first := true
	var paths := []
	var blocked := []
	var yards := []
	var waters := []
	var houses := []
	var anchors := []
	var hero := Vector3(0, 0, 2)
	var goals := []
	var stops := []
	var terrain := {}
	for o in objects:
		var role := str(o.get("role", "obstacle"))
		if role == "terrain":
			terrain = o
			continue
		if bool(o.get("afloat", false)):          # корабель у морі не розсуває острова
			continue
		var p: Vector3 = Props.pos_of(o)
		var s: Vector3 = Props.size_of(o)
		var pt := Vector2(p.x, p.z)
		var hs := Vector2(s.x, s.z) * 0.5
		bounds = Rect2(pt, Vector2.ZERO) if first else bounds.expand(pt)
		first = false
		var shape := str(o.get("shape", ""))
		if role == "player":
			hero = p
		elif role == "goal":
			goals.append(p)
		elif role in ["npc", "item"]:
			stops.append(p)
		if shape == "hidden":
			continue
		if shape == "path" and typeof(o.get("points", null)) == TYPE_ARRAY and (o["points"] as Array).size() >= 2:
			var pp: Array = o["points"]
			for i in mini(pp.size(), 15) - 1:
				paths.append([Vector2(float(pp[i][0]), float(pp[i][1])), Vector2(float(pp[i + 1][0]), float(pp[i + 1][1])), clampf(minf(s.x, s.z) * 0.5, 0.6, 3.0)])
				bounds = bounds.expand(paths[-1][0])
			continue
		if shape == "path":
			var w := minf(s.x, s.z) * 0.5
			var ax := Vector2(maxf(s.x * 0.5 - w, 0.0), 0) if s.x > s.z else Vector2(0, maxf(s.z * 0.5 - w, 0.0))
			paths.append([pt - ax, pt + ax, clampf(w, 0.6, 3.0)])
			continue
		if role == "water":
			waters.append(Rect2(pt - hs, hs * 2.0))
		if shape == "house":
			houses.append(o)
			if str(o.get("style", "")) != "shed":
				yards.append(Vector4(pt.x, pt.y, hs.x + 0.4, hs.y + 0.4))
		if not role in ["decor", "water"] or shape in ["house", "well"]:
			anchors.append(Vector3(pt.x, pt.y, maxf(hs.x, hs.y) if shape != "fence" else 0.5))
		if role in ["npc", "enemy", "boss"]:                 # місце для зустрічі: дерева не затуляють персонажа
			stops.append(p)
			anchors.append(Vector3(pt.x, pt.y, 4.0))
		if maxf(s.x, s.z) < 60.0:
			blocked.append(Rect2(pt - hs, hs * 2.0).grow(0.12 if shape == "fence" else 0.3))
	if first:
		bounds = Rect2(-10, -10, 20, 20)
	var room := Rect2()
	var rm = lv.get("room", lv.get("floor_area", null))
	if typeof(rm) == TYPE_ARRAY and rm.size() == 4:      # дія в хаті: довкола стін — двір, у стінах — підлога
		room = Rect2(float(rm[0]), float(rm[1]), float(rm[2]) - float(rm[0]), float(rm[3]) - float(rm[1]))
		blocked.append(room.grow(0.25))
		yards.append(Vector4(room.get_center().x, room.get_center().y, room.size.x * 0.5 + 0.6, room.size.y * 0.5 + 0.6))
		anchors.append(Vector3(room.get_center().x, room.get_center().y, room.size.length() * 0.5))
		if paths.is_empty() and not goals.is_empty():
			var ex := Vector2(goals[0].x, goals[0].z)
			paths.append([ex, ex + (ex - room.get_center()).normalized() * 40.0, 1.1])
	if paths.is_empty():                              # агент не поклав стежки — протоптуємо від героя через зустрічі до цілі
		var pts := [Vector2(hero.x, hero.z)]
		if not goals.is_empty():
			var end := Vector2(goals[0].x, goals[0].z)
			var dir := end - Vector2(hero.x, hero.z)
			var mids := []
			for q in stops:
				var v := Vector2(q.x, q.z) - Vector2(hero.x, hero.z)
				var t := v.dot(dir) / maxf(dir.length_squared(), 0.01)
				if t > 0.12 and t < 0.9:
					mids.append([t, Vector2(q.x, q.z).move_toward(Vector2(hero.x, hero.z) + dir * t, 1.4)])
			mids.sort_custom(func(a, b): return a[0] < b[0])
			for m in mids:
				if pts[-1].distance_to(m[1]) > 4.0:
					pts.append(m[1])
			pts.append(end)
			var out := end + dir.normalized() * 14.0       # стежка йде далі, а не обривається на цілі
			pts.append(out)
		for i in pts.size() - 1:
			paths.append([pts[i], pts[i + 1], 1.05])
	paths = _detour(paths, objects)
	if float(base.get("paved", 0.0)) > 0.5 and not paths.is_empty():      # вулиця ширша й починається задовго до героя
		for s in paths:
			s[2] = maxf(float(s[2]), 1.7)
		var d0: Vector2 = ((paths[0][0] as Vector2) - paths[0][1]).normalized()
		paths.push_front([paths[0][0] + d0 * 34.0, paths[0][0], 1.7])
	for hs2 in houses:                                 # від дверей кожної хати — стежинка до дороги
		var hp: Vector3 = Props.pos_of(hs2)
		var h2 := Vector2(hp.x, hp.z)
		var near := closest(h2, paths)
		if str(hs2.get("style", "")) != "shed" and h2.distance_to(near) < 16.0 and paths.size() < MAX_PATHS:
			paths.append([h2, near, 0.55])
	var zones := []
	for z in (lv.get("zones", []) if typeof(lv.get("zones", [])) == TYPE_ARRAY else []):
		if typeof(z) == TYPE_DICTIONARY and typeof(z.get("c", null)) == TYPE_ARRAY and (z["c"] as Array).size() >= 2:
			zones.append({"c": Vector2(float(z["c"][0]), float(z["c"][1])), "r": float(z.get("r", 10.0)), "env": str(z.get("env", "clearing"))})
	var play := bounds.grow(6.0)
	var noise := FastNoiseLite.new()
	noise.seed = int(terrain.get("seed", 7))
	noise.frequency = clampf(float(terrain.get("roughness", 0.06)), 0.01, 0.3)
	var hills := FastNoiseLite.new()
	hills.seed = 11 + int(terrain.get("seed", 7))
	hills.frequency = 0.011
	hills.fractal_octaves = 3
	var gully := FastNoiseLite.new()
	gully.seed = 41
	gully.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	gully.frequency = 0.013
	gully.fractal_octaves = 2
	return {"erosion": fx_num(look, "erosion", 0.0), "gully": gully, "kind": kind, "look": look, "base": base, "bounds": bounds, "play": play, "paths": paths, "blocked": blocked, "yards": yards, "waters": waters, "houses": houses,
		"anchors": anchors, "hero": hero, "goals": goals, "stops": stops, "zones": zones, "room": room, "terrain": terrain, "noise": noise, "hills": hills,
		"amp": clampf(float(terrain.get("height", 2.5)), 0.0, 6.0) if not terrain.is_empty() else 0.0}


static func _detour(paths: Array, objects: Array) -> Array:
	## Стежка обходить криницю, діжку чи камінь, що стоять просто на ній.
	var out := []
	for s in paths:
		var a: Vector2 = s[0]
		var b: Vector2 = s[1]
		var dir := (b - a).normalized()
		var side := Vector2(-dir.y, dir.x)
		var pts := []
		for o in objects:
			if str(o.get("role", "obstacle")) != "obstacle" or str(o.get("shape", "")) in ["fence", "hidden", "path", "house"] or out.size() + pts.size() > 9:
				continue
			var p: Vector3 = Props.pos_of(o)
			var sz: Vector3 = Props.size_of(o)
			var rad := maxf(sz.x, sz.z) * 0.5
			var v := Vector2(p.x, p.z) - a
			var t := v.dot(dir)
			var off := v.dot(side)
			if rad < 0.3 or rad > 3.0 or t < rad + 2.5 or t > a.distance_to(b) - rad - 2.5 or absf(off) > rad + float(s[2]) * 0.55:
				continue
			var way := -1.0 if off > 0.0 else 1.0
			pts.append([t, a + dir * t + side * (off + way * (rad + float(s[2]) + 0.35)), rad])
		pts.sort_custom(func(x, y): return x[0] < y[0])
		var prev := a
		for q in pts:
			if prev.distance_to(q[1]) > 2.5:
				out.append([prev, q[1], s[2]])
				prev = q[1]
		out.append([prev, b, s[2]])
	return out


static func closest(p: Vector2, paths: Array) -> Vector2:
	var best := p + Vector2(1e5, 0)
	for s in paths:
		var q := Geometry2D.get_closest_point_to_segment(p, s[0], s[1])
		if p.distance_squared_to(q) < p.distance_squared_to(best):
			best = q
	return best


static func path_dist(p: Vector2, paths: Array) -> float:
	var d := 1e6
	for s in paths:
		d = minf(d, p.distance_to(Geometry2D.get_closest_point_to_segment(p, s[0], s[1])) - float(s[2]))
	return d


static func rect_dist(p: Vector2, r: Rect2) -> float:
	return p.distance_to(p.clamp(r.position, r.end))


static func height(pl: Dictionary, x: float, z: float) -> float:
	## Висота землі. На шляху героя й біля об'єктів — рівно (0), далі — пагорби, до обрію — вищі.
	var p := Vector2(x, z)
	var h := 0.0
	if float(pl["amp"]) > 0.0:
		var d := path_dist(p, pl["paths"]) - 0.6
		for a in pl["anchors"]:
			d = minf(d, p.distance_to(Vector2(a.x, a.y)) - a.z - 0.8)
		if d > 0.0:
			var k := clampf(d / 7.0, 0.0, 1.0)
			h = ((pl["noise"] as FastNoiseLite).get_noise_2d(x, z) * 0.5 + 0.5) * float(pl["amp"]) * k * k * (3.0 - 2.0 * k)
	var out := rect_dist(p, pl["play"])
	if out > 0.0:
		var k2 := clampf((out - 2.0) / 70.0, 0.0, 1.0)
		var n := (pl["hills"] as FastNoiseLite).get_noise_2d(x, z)
		var side := clampf(path_dist(p, pl["paths"]) / 14.0, 0.15, 1.0)
		var tall := float((pl["base"] as Dictionary).get("hills", 1.0))
		if pl["kind"] == "sea":                          # острів: берег іде під воду
			return lerpf(h, -3.4 + n * 0.6, smoothstep(9.0, 30.0, out + n * 9.0))
		var up := (maxf(n + 0.42, 0.0) * 15.0 + 1.6) * k2 * k2 * (3.0 - 2.0 * k2) * side * tall
		var er := float(pl.get("erosion", 0.0))
		if er > 0.0:                                  # вода прорізала схили: гострі гребені, між ними — яри
			var cut := absf((pl["gully"] as FastNoiseLite).get_noise_2d(x + n * 34.0, z - n * 34.0))
			var fine := absf((pl["gully"] as FastNoiseLite).get_noise_2d(x * 2.3 + 400.0, z * 2.3))
			up *= lerpf(1.0, 0.42 + 1.75 * minf(cut * 2.4, 1.0) + 0.35 * minf(fine * 2.0, 1.0), er)
		h += up
		h += clampf((out - 120.0) / 200.0, 0.0, 1.0) * 14.0 * tall
	for w in pl["waters"]:
		var wd := rect_dist(p, w)
		if wd < 5.0:
			h *= clampf(wd / 5.0, 0.0, 1.0)
	return h


static func _zone_at(pl: Dictionary, p: Vector2) -> String:
	var best := ""
	var bd := 1e9
	for z in pl["zones"]:
		var d: float = p.distance_to(z["c"]) - float(z["r"])
		if d < bd:
			bd = d
			best = z["env"]
	return best if bd < 14.0 and BIOMES.has(best) else str(pl["kind"])


# ------------------------------------------------------------------ земля
static func _lines(a: float, b: float) -> PackedFloat32Array:
	## Лінії сітки: у грі — щометра, далі — дедалі рідше до обрію.
	var out := PackedFloat32Array()
	var side := []
	var st := 1.6
	var x := 0.0
	while x < FAR:
		x += st
		st *= 1.17
		side.append(x)
	for i in range(side.size() - 1, -1, -1):
		out.append(a - side[i])
	var n := int(round(b - a))
	for i in n + 1:
		out.append(a + i)
	for s in side:
		out.append(b + s)
	return out


static func _green(kind: String) -> bool:
	return kind in ["village", "home", "clearing", "meadow", "path", "forest", "water", "castle", "mountain", "swamp", "jungle"]


static func make_ground(pl: Dictionary, detail: Texture2D) -> StaticBody3D:
	var play: Rect2 = pl["play"]
	var x0 := floorf(play.position.x - 16.0)
	var z0 := floorf(play.position.y - 16.0)
	var x1 := ceilf(play.end.x + 16.0)
	var z1 := ceilf(play.end.y + 16.0)
	var xs := _lines(x0, x1)
	var zs := _lines(z0, z1)
	var nx := xs.size()
	var nz := zs.size()
	var hs := PackedFloat32Array()
	hs.resize(nx * nz)
	for j in nz:
		for i in nx:
			hs[j * nx + i] = height(pl, xs[i], zs[j])
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	verts.resize(nx * nz)
	norms.resize(nx * nz)
	for j in nz:
		var j0 := maxi(j - 1, 0)
		var j1 := mini(j + 1, nz - 1)
		for i in nx:
			var i0 := maxi(i - 1, 0)
			var i1 := mini(i + 1, nx - 1)
			var k := j * nx + i
			verts[k] = Vector3(xs[i], hs[k], zs[j])
			norms[k] = Vector3((hs[j * nx + i0] - hs[j * nx + i1]) / (xs[i1] - xs[i0]), 1.0, (hs[j0 * nx + i] - hs[j1 * nx + i]) / (zs[j1] - zs[j0])).normalized()
	var idx := PackedInt32Array()
	idx.resize((nx - 1) * (nz - 1) * 6)
	var q := 0
	for j in nz - 1:
		for i in nx - 1:
			var a := j * nx + i
			for v in [a, a + 1, a + nx, a + 1, a + nx + 1, a + nx]:
				idx[q] = v
				q += 1
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts
	arr[Mesh.ARRAY_NORMAL] = norms
	arr[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	var bio: Dictionary = pl["base"]
	var segs := []
	var wd := PackedFloat32Array()
	for s in pl["paths"]:
		if segs.size() < MAX_PATHS:
			segs.append(Vector4(s[0].x, s[0].y, s[1].x, s[1].y))
			wd.append(float(s[2]))
	var zn := []
	var za := []
	var zbb := []
	for z in pl["zones"]:
		if zn.size() < MAX_ZONES:
			zn.append(Vector4(z["c"].x, z["c"].y, z["r"], 1.0 if z["env"] == "forest" and _green(pl["kind"]) else 0.0))
			var zb: Dictionary = BIOMES.get(z["env"], bio)
			var other: bool = z["env"] != pl["kind"] and BIOMES.has(z["env"]) and not (_green(z["env"]) and _green(pl["kind"]))
			za.append(Color(zb["a"], 1.0 if other else 0.0))
			zbb.append(zb["b"])
	if pl["zones"].is_empty() and pl["kind"] == "forest":
		zn.append(Vector4(play.get_center().x, play.get_center().y, maxf(play.size.x, play.size.y), 1.0))
	var yd: Array = (pl["yards"] as Array).slice(0, 8)
	var par := {"noise": tex("noise"), "grass_a": bio["a"], "grass_b": bio["b"], "path_n": segs.size(), "zone_n": zn.size(), "yard_n": yd.size(),
		"fields": bio["fields"], "play": Vector4(play.position.x, play.position.y, play.end.x, play.end.y), "winter": 1.0 if pl["kind"] == "winter" else 0.0,
		"dirt": bio.get("dirt", Color(0.66, 0.52, 0.36)), "paved": float(bio.get("paved", 0.0)), "stony": 0.0 if pl["kind"] in ["sea", "desert", "space", "cave", "underwater"] else 1.0,
		"shore": 1.0 if pl["kind"] == "sea" else 0.0,
		"detail_on": 1.0 if detail else 0.0, "rocky": 0.0 if pl["kind"] in ["sea", "desert", "city"] else fx_num(pl["look"], "erosion", 0.0),
		"moss": fx_num(pl["look"], "moss", 0.0), "peaks": fx_num(pl["look"], "peaks", 0.0), "wet": fx_num(pl["look"], "wet", 0.0)}
	if detail:
		par["detail_tex"] = detail
	while segs.size() < MAX_PATHS:
		segs.append(Vector4.ZERO)
		wd.append(0.0)
	while zn.size() < MAX_ZONES:
		zn.append(Vector4.ZERO)
	while za.size() < MAX_ZONES:
		za.append(Color(0, 0, 0, 0))
		zbb.append(Color(0, 0, 0, 0))
	par["zone_a"] = za
	par["zone_b"] = zbb
	while yd.size() < 8:
		yd.append(Vector4.ZERO)
	par["paths"] = segs
	par["widths"] = wd
	par["zones"] = zn
	par["yards"] = yd
	var mi := MeshInstance3D.new()
	mi.name = "GroundMesh"
	mi.mesh = mesh
	mi.material_override = _shader_mat(GROUND_SHADER, par)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var body := StaticBody3D.new()
	body.name = "Ground"
	body.add_child(mi)
	var w := int(x1 - x0) + 1
	var d := int(z1 - z0) + 1
	var data := PackedFloat32Array()
	data.resize(w * d)
	for j in d:
		for i in w:
			data[j * w + i] = height(pl, x0 + i, z0 + j)
	var hm := HeightMapShape3D.new()
	hm.map_width = w
	hm.map_depth = d
	hm.map_data = data
	var cs := CollisionShape3D.new()
	cs.shape = hm
	cs.position = Vector3((x0 + x1) * 0.5, 0, (z0 + z1) * 0.5)
	body.add_child(cs)
	for wl in [[Vector3((x0 + x1) * 0.5, 4, z0), Vector3(x1 - x0, 20, 0.5)], [Vector3((x0 + x1) * 0.5, 4, z1), Vector3(x1 - x0, 20, 0.5)],
			[Vector3(x0, 4, (z0 + z1) * 0.5), Vector3(0.5, 20, z1 - z0)], [Vector3(x1, 4, (z0 + z1) * 0.5), Vector3(0.5, 20, z1 - z0)]]:
		var bs := BoxShape3D.new()                     # край світу: далі герой не піде (і не впаде)
		bs.size = wl[1]
		var wc := CollisionShape3D.new()
		wc.shape = bs
		wc.position = wl[0]
		body.add_child(wc)
	return body


# ------------------------------------------------------------------ рослини
static func _clump() -> ArrayMesh:
	if _meshes.has("clump"):
		return _meshes["clump"]
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 12:
		var a := rng.randf() * TAU
		var o := Vector3(rng.randf_range(-0.34, 0.34), 0, rng.randf_range(-0.34, 0.34))
		var d := Vector3(cos(a), 0, sin(a))
		var side := Vector3(-d.z, 0, d.x) * rng.randf_range(0.016, 0.026)
		var h := rng.randf_range(0.16, 0.34)
		var lean := d * rng.randf_range(0.04, 0.17)
		var m := o + lean * 0.35 + Vector3(0, h * 0.6, 0)
		var t := o + lean + Vector3(0, h, 0)
		if i % 2 == 1:                                 # половина травинок — з одного трикутника (легше для планшета)
			for v in [[o - side, 0.0], [o + side, 0.0], [t, 1.0]]:
				st.set_uv(Vector2(0.5, v[1]))
				st.set_color(Color.WHITE)
				st.set_normal(Vector3.UP)
				st.add_vertex(v[0])
			continue
		for v in [[o - side, 0.0], [o + side, 0.0], [m + side * 0.8, 0.6], [o - side, 0.0], [m + side * 0.8, 0.6], [m - side * 0.8, 0.6], [m - side * 0.8, 0.6], [m + side * 0.8, 0.6], [t, 1.0]]:
			st.set_uv(Vector2(0.5, v[1]))
			st.set_color(Color.WHITE)
			st.set_normal(Vector3.UP)
			st.add_vertex(v[0])
	_meshes["clump"] = st.commit()
	return _meshes["clump"]


static func _flower(col: Color, petals: int, r: float, h: float, core: Color) -> ArrayMesh:
	var b := Builder.new()
	b.tube("paint", Vector3.ZERO, Vector3(0.01, h, 0), 0.008, 0.006, 3, Color(0.30, 0.50, 0.16))
	var c := Vector3(0.01, h, 0)
	for i in petals:
		var a := TAU * i / petals
		var d := Vector3(cos(a), 0.28, sin(a))
		var s := Vector3(-sin(a), 0, cos(a)) * r * (1.9 / petals + 0.18)
		b.quad("paint", c, c + d * r * 0.7 - s, c + d * r * 1.05, c + d * r * 0.7 + s, Vector2.ZERO, Vector2.ONE, col.darkened(0.1 * (i % 2)), Vector3(d.x * 0.4, 1, d.z * 0.4).normalized())
		b.quad("paint", c, c + d * r * 0.7 + s, c + d * r * 1.05, c + d * r * 0.7 - s, Vector2.ZERO, Vector2.ONE, col.darkened(0.1 * (i % 2)), Vector3(d.x * 0.4, 1, d.z * 0.4).normalized())
	b.ball("paint", c + Vector3(0, r * 0.12, 0), Vector3(r * 0.32, r * 0.22, r * 0.32), core, 6, 4)
	return b.done()


static func sunflower_mesh(mallow := false) -> ArrayMesh:
	var key := "mallow" if mallow else "sunflower"
	if _meshes.has(key):
		return _meshes[key]
	var b := Builder.new()
	var g := Color(0.33, 0.50, 0.17)
	b.tube("paint", Vector3.ZERO, Vector3(0.02, 1.0, -0.03), 0.018, 0.012, 5, g)
	for i in 7:
		var a := i * 2.4
		var y := 0.16 + i * 0.10
		var d := Vector3(cos(a), 0.15, sin(a))
		var s := Vector3(-sin(a), 0, cos(a)) * 0.075
		var c := Vector3(0.01, y, -0.01)
		for f in [1.0, -1.0]:
			b.quad("paint", c, c + d * 0.12 - s * f, c + d * 0.24 + Vector3(0, -0.06, 0), c + d * 0.12 + s * f, Vector2.ZERO, Vector2.ONE, g.lightened(0.05 * (i % 3)), Vector3(d.x * 0.3, 1, d.z * 0.3).normalized())
	if mallow:
		for i in 9:
			var a := i * 2.0
			var y := 0.38 + i * 0.075
			var c := Vector3(cos(a) * 0.045, y, sin(a) * 0.045)
			var pink: Color = [Color(0.90, 0.32, 0.50), Color(0.97, 0.72, 0.80), Color(0.72, 0.10, 0.25)][i % 3]
			b.ball("paint", c, Vector3(0.062, 0.05, 0.062) * (1.15 - i * 0.07), pink, 7, 4)
			b.ball("paint", c * Vector3(1.9, 1, 1.9) , Vector3.ONE * 0.014, Color(0.98, 0.9, 0.5), 5, 3)
	else:
		var c := Vector3(0.02, 1.02, -0.06)
		var n := Vector3(0, 0.25, -1).normalized()
		var bas := Basis.looking_at(n, Vector3.UP)
		for ring in 2:
			for i in 15:
				var a := TAU * (i + ring * 0.5) / 15
				var d := bas * Vector3(cos(a), sin(a), 0)
				var s := bas * Vector3(-sin(a), cos(a), 0) * 0.026
				for f in [1.0, -1.0]:
					b.quad("paint", c + d * 0.06, c + d * 0.12 - s * f + n * 0.02, c + d * (0.185 - ring * 0.02) + n * 0.01 * ring, c + d * 0.12 + s * f + n * 0.02, Vector2.ZERO, Vector2.ONE, Color(0.98, 0.76, 0.08).darkened(0.12 * ring), n)
		b.tube("paint", c - n * 0.03, c + n * 0.025, 0.08, 0.075, 12, Color(0.32, 0.18, 0.07))
	_meshes[key] = b.done()
	return _meshes[key]


static func _scatter_mm(mesh: Mesh, items: Array, far: float, shadow: bool, custom := false) -> MultiMeshInstance3D:
	## items: [Transform3D, Color]
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = not custom
	mm.use_custom_data = custom
	mm.mesh = mesh
	mm.instance_count = items.size()
	for i in items.size():
		mm.set_instance_transform(i, items[i][0])
		if custom:
			mm.set_instance_custom_data(i, items[i][1])
		else:
			mm.set_instance_color(i, items[i][1])
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if far > 0.0:
		mi.visibility_range_end = far
		mi.visibility_range_end_margin = 6.0
		mi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
	return mi


static func _busy(p: Vector2, rects: Array, grow: float) -> bool:
	for r in rects:
		if (r as Rect2).grow(grow).has_point(p):
			return true
	return false


static func add_plants(root: Node3D, pl: Dictionary, quality: int, body: StaticBody3D) -> void:
	var play: Rect2 = pl["play"]
	var rng := RandomNumberGenerator.new()
	rng.seed = 1234 + int(play.get_area())
	var winter: bool = pl["kind"] == "winter"
	var bio: Dictionary = pl["base"]
	var lush := float(bio.get("grass", 1.0))
	var blocked: Array = pl["blocked"] + pl["waters"]
	var paths: Array = pl["paths"]
	# --- дерева: рідко в грі (не на шляху й не перед камерою), густо довкола, гаї на пагорбах
	var trees := {}
	var spots := []
	var put_tree := func(p: Vector2, env: String, solid: bool, scale: float) -> void:
		var list: Array = BIOMES[env]["trees"]
		var kind: String = list[rng.randi() % list.size()]
		var h: float = {"tree": 6.2, "apple": 3.7, "birch": 7.4, "poplar": 11.0, "willow": 6.0, "pine": 8.6, "palm": 6.6, "cactus": 2.6, "dead": 5.2, "seaweed": 3.2, "coral": 1.7, "coral2": 1.4, "stalagmite": 4.2, "crystal": 1.7, "toadstool": 2.0, "moonrock": 1.5}.get(kind, 6.0) * rng.randf_range(0.78, 1.22) * scale
		var y := height(pl, p.x, p.y)
		var key := "%s|%d" % [kind, rng.randi() % 3]
		if not trees.has(key):
			trees[key] = [[], []]
		var v := rng.randf_range(0.84, 1.14)
		var warm := rng.randf_range(0.92, 1.18)
		var it := [Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(h * rng.randf_range(0.92, 1.12), h, h * rng.randf_range(0.92, 1.12))), Vector3(p.x, y - 0.05, p.y)),
			Color(v * warm, v, v * 0.95, 1.0)]
		trees[key][0 if rect_dist(p, play) < (4.0 if quality < 2 else 14.0) else 1].append(it)
		spots.append(p)
		if solid:
			var cs := CollisionShape3D.new()
			var cy := CylinderShape3D.new()
			cy.radius = 0.28
			cy.height = 4.0
			cs.shape = cy
			cs.position = Vector3(p.x, y + 2.0, p.y)
			body.add_child(cs)
	var dens: float = [0.6, 0.85, 1.0][clampi(quality, 0, 2)]
	var near := play.grow(24.0)
	var want := int(near.get_area() * 0.055 * dens)
	for i in want * 2:
		var p := Vector2(rng.randf_range(near.position.x, near.end.x), rng.randf_range(near.position.y, near.end.y))
		var env := _zone_at(pl, p)
		var out := rect_dist(p, play)
		var wood: float = BIOMES[env]["wood"]
		if rng.randf() > clampf(wood * (0.26 + clampf(out / 16.0, 0.0, 1.0) * 0.5) * (1.6 if env == "forest" else 1.0), 0.02, 1.0):
			continue
		var pd := path_dist(p, paths)
		if pd < (3.6 if env == "forest" else 5.0) or _busy(p, blocked, 1.7):
			continue
		if pl["kind"] == "sea" and out > 10.0:
			continue
		var hp: Vector3 = pl["hero"]                         # за спиною героя — місце для камери
		if Vector2(p.x - hp.x, p.y - hp.z).length() < 8.5:
			continue
		var stage := false
		for a in pl["stops"]:
			if Vector2(p.x - a.x, p.y - a.z).length() < 4.6:
				stage = true
				break
		if stage:
			continue
		var close := false
		var gap := 2.7 if env == "forest" else 4.2
		for s in spots:
			if s.distance_squared_to(p) < gap * gap:
				close = true
				break
		if not close:
			put_tree.call(p, env, out < 17.0, 1.0)
	var groves := FastNoiseLite.new()
	groves.seed = 77
	groves.frequency = 0.02
	var c := play.get_center()
	var far_n := int([260, 480, 900][clampi(quality, 0, 2)])
	for i in far_n:
		var a := rng.randf() * TAU
		var r := maxf(play.size.x, play.size.y) * 0.5 + 22.0 + pow(rng.randf(), 1.5) * 190.0
		var p := c + Vector2(cos(a), sin(a)) * r
		if rect_dist(p, near) < 1.0 or path_dist(p, paths) < 5.0:
			continue
		if groves.get_noise_2d(p.x, p.y) < (0.05 if pl["kind"] != "forest" else -0.35):
			continue
		if pl["kind"] == "sea" and rect_dist(p, play) > 14.0:
			continue
		put_tree.call(p, "path" if pl["kind"] in ["village", "home", "clearing", "meadow", "path", "water"] else str(pl["kind"]), false, 1.1)
	for key in trees:
		var kv: PackedStringArray = (key as String).split("|")
		for f in 2:
			if not trees[key][f].is_empty():
				root.add_child(_scatter_mm(tree_mesh(kv[0], int(kv[1]), winter), trees[key][f], 0.0, f == 0, true))
	# --- кущі
	var bushes := [[], [], []]
	for i in int(near.get_area() * 0.020 * dens * float(bio.get("bush", 1.0))):
		var p := Vector2(rng.randf_range(near.position.x, near.end.x), rng.randf_range(near.position.y, near.end.y))
		if path_dist(p, paths) < 2.2 or _busy(p, blocked, 0.9) or groves.get_noise_2d(p.x * 3.0, p.y * 3.0) < 0.0:
			continue
		if pl["kind"] == "sea" and rect_dist(p, play) > 7.0:
			continue
		var h := rng.randf_range(0.7, 1.7)
		var v := rng.randf_range(0.82, 1.15)
		bushes[rng.randi() % 3].append([Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(h, h * 0.9, h)), Vector3(p.x, height(pl, p.x, p.y) - 0.06, p.y)), Color(v, v, v, 1.0)])
	for v in 3:
		if not bushes[v].is_empty():
			root.add_child(_scatter_mm(tree_mesh("bush", v, winter), bushes[v], 90.0, true, true))
	# --- трава клаптями 14×14 м: далекі клапті не малюються
	var grass_mat := _shader_mat(GRASS_SHADER, {"noise": tex("noise"), "grass_a": bio.get("gcol", bio["a"]), "grass_b": (bio["gcol"] as Color).lightened(0.12) if bio.has("gcol") else bio["b"]})
	var per: float = [1.1, 2.6, 4.6][clampi(quality, 0, 2)] * (0.12 if winter else lush)
	var reach := play.grow(9.0)
	var cell := 14.0
	var patch := FastNoiseLite.new()
	patch.seed = 3
	patch.frequency = 0.09
	var flowers := {}
	var fkinds := ["poppy", "daisy", "corn", "butter"]
	var gx := int(ceilf(reach.size.x / cell))
	var gz := int(ceilf(reach.size.y / cell))
	per = minf(per, [9000.0, 20000.0, 42000.0][clampi(quality, 0, 2)] / maxf(reach.get_area(), 1.0))
	for cz in (gz if lush > 0.0 else 0):
		for cx in gx:
			var o := reach.position + Vector2(cx, cz) * cell
			var items := []
			for i in int(cell * cell * per):
				var p := o + Vector2(rng.randf(), rng.randf()) * cell
				var pd := path_dist(p, paths)
				if pd < 0.12 + rng.randf() * 0.35 or _busy(p, blocked, -0.05):
					continue
				var env := _zone_at(pl, p)
				if env == "forest" and rng.randf() < 0.55:
					continue
				if pd < 2.6 and float(bio.get("paved", 0.0)) > 0.5:      # на тротуарі трава не росте
					continue
				if env != pl["kind"] and float(BIOMES[env].get("grass", 1.0)) < rng.randf():
					continue
				var tall := clampf(0.55 + pd * 0.13, 0.55, 1.15) + patch.get_noise_2d(p.x, p.y) * 0.45
				var s := rng.randf_range(0.8, 1.25)
				var t := Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s, maxf(s * tall, 0.3), s)), Vector3(p.x, height(pl, p.x, p.y) - 0.015, p.y))
				var g := rng.randf_range(0.86, 1.12) * (0.72 if env == "forest" else 1.0)
				items.append([t, Color(g, g, g)])
				var fl: float = BIOMES[env]["flowers"]
				if fl > 0.0 and pd > 0.35 and rng.randf() < 0.10 * fl * clampf(1.0 + patch.get_noise_2d(p.x + 90, p.y) * 4.0, 0.0, 3.0) * 4.6 / maxf(per, 1.0) * 0.6:
					var k: String = fkinds[int(clampf((patch.get_noise_2d(p.x * 0.7, p.y * 0.7 + 300) * 0.9 + 0.5) * 4.0 + rng.randf_range(-0.7, 0.7), 0, 3.99))]
					if not flowers.has(k):
						flowers[k] = []
					flowers[k].append([Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3.ONE * rng.randf_range(0.85, 1.35)), t.origin), Color.WHITE])
			if not items.is_empty():
				var mi := _scatter_mm(_clump(), items, [26.0, 38.0, 55.0][clampi(quality, 0, 2)], false)
				mi.material_override = grass_mat
				mi.add_to_group("hv_grass")
				root.add_child(mi)
	var fm := {"poppy": [Color(0.90, 0.12, 0.08), 5, 0.075, 0.40, Color(0.10, 0.08, 0.08)], "daisy": [Color(0.98, 0.98, 0.95), 9, 0.06, 0.33, Color(0.97, 0.78, 0.12)],
		"corn": [Color(0.25, 0.35, 0.92), 8, 0.05, 0.38, Color(0.35, 0.20, 0.65)], "butter": [Color(0.99, 0.84, 0.12), 6, 0.045, 0.27, Color(0.92, 0.62, 0.05)]}
	for k in flowers:
		if not _meshes.has(k):
			_meshes[k] = _flower(fm[k][0], fm[k][1], fm[k][2], fm[k][3], fm[k][4])
		root.add_child(_scatter_mm(_meshes[k], flowers[k], 45.0, false))
	# --- камінці край стежки
	var stones := []
	for i in int(play.get_area() * 0.035 * float(bio.get("stone", 1.0))):
		var p := Vector2(rng.randf_range(play.position.x, play.end.x), rng.randf_range(play.position.y, play.end.y))
		var pd := path_dist(p, paths)
		if pd < -0.25 or pd > 5.0 or _busy(p, blocked, 0.1) or rng.randf() < pd * 0.18:
			continue
		var r := rng.randf_range(0.04, 0.14)
		stones.append([Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(r * 1.35, r * 0.75, r)), Vector3(p.x, height(pl, p.x, p.y) + r * 0.1, p.y)), Color.WHITE.darkened(rng.randf() * 0.35)])
	if not stones.is_empty():
		if not _meshes.has("pebble"):
			var pb := Builder.new()
			pb.ball("stone", Vector3.ZERO, Vector3.ONE, Color.WHITE, 8, 5)
			_meshes["pebble"] = pb.done()
		root.add_child(_scatter_mm(_meshes["pebble"], stones, 50.0, false))


static func add_yards(root: Node3D, pl: Dictionary) -> void:
	## Біля хат — соняшники й мальви, поліно й копиця: село живе. Лише на вільних місцях, осторонь стежок.
	if not pl["kind"] in ["village", "home", "meadow", "forest"] or str((pl["look"] as Dictionary).get("culture", "ua")) != "ua":
		return
	var rng := RandomNumberGenerator.new()
	rng.seed = 91
	var blocked: Array = pl["blocked"]
	var kinds := [[], []]
	for o in pl["houses"]:
		if str(o.get("style", "")) == "shed":
			continue
		var p: Vector3 = Props.pos_of(o)
		var s: Vector3 = Props.size_of(o)
		for i in 26:
			var side := rng.randi() % 4
			var off := rng.randf_range(0.75, 1.7)
			var q := Vector2.ZERO
			match side:
				0: q = Vector2(p.x - s.x * 0.5 - off, p.z + rng.randf_range(-0.5, 0.5) * s.z)
				1: q = Vector2(p.x + s.x * 0.5 + off, p.z + rng.randf_range(-0.5, 0.5) * s.z)
				2: q = Vector2(p.x + rng.randf_range(-0.5, 0.5) * s.x, p.z - s.z * 0.5 - off)
				_: q = Vector2(p.x + rng.randf_range(-0.5, 0.5) * s.x, p.z + s.z * 0.5 + off)
			if path_dist(q, pl["paths"]) < 0.8 or _busy(q, blocked, 0.05):
				continue
			var h := rng.randf_range(1.2, 2.0)
			var yaw := atan2(q.x - p.x, q.y - p.z) + PI + rng.randf_range(-0.5, 0.5)
			kinds[i % 2].append([Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3.ONE * h), Vector3(q.x, height(pl, q.x, q.y), q.y)), Color.WHITE])
	for i in 2:
		if not kinds[i].is_empty():
			root.add_child(_scatter_mm(sunflower_mesh(i == 1), kinds[i], 80.0, true))


static func _corner_mesh(kind: String) -> ArrayMesh:
	if _meshes.has("corner_" + kind):
		return _meshes["corner_" + kind]
	var b := Builder.new()
	var rng := RandomNumberGenerator.new()
	rng.seed = 8
	match kind:
		"log":                                        # повалений стовбур із гілкою, мохом і грибами
			b.tube("bark", Vector3(-1.6, 0.26, 0), Vector3(1.6, 0.22, 0.15), 0.27, 0.22, 12)
			b.tube("wood", Vector3(-1.6, 0.26, 0), Vector3(-1.62, 0.26, 0), 0.25, 0.25, 12, Color(1.5, 1.4, 1.2))
			b.tube("bark", Vector3(0.5, 0.4, 0), Vector3(0.9, 0.85, -0.35), 0.08, 0.04, 6)
			for i in 7:
				b.ball("paint", Vector3(rng.randf_range(-1.3, 1.3), 0.46, rng.randf_range(-0.08, 0.12)), Vector3(0.22, 0.05, 0.14), Color(0.36, 0.52, 0.16), 8, 4)
		"stump":
			b.tube("bark", Vector3(0, -0.05, 0), Vector3(0, 0.42, 0), 0.40, 0.31, 14)
			b.tube("wood", Vector3(0, 0.41, 0), Vector3(0, 0.43, 0), 0.30, 0.30, 14, Color(1.6, 1.5, 1.3))
			for i in 5:
				var a := TAU * i / 5.0 + 0.3
				b.tube("bark", Vector3(cos(a) * 0.30, 0.10, sin(a) * 0.30), Vector3(cos(a) * 0.62, -0.04, sin(a) * 0.62), 0.10, 0.04, 6)
		"mushrooms":
			for i in 6:
				var p := Vector3(rng.randf_range(-0.4, 0.4), 0, rng.randf_range(-0.35, 0.35))
				var h := rng.randf_range(0.10, 0.22)
				b.tube("paint", p, p + Vector3(0, h, 0), h * 0.22, h * 0.16, 7, Color(0.95, 0.92, 0.85))
				b.ball("paint", p + Vector3(0, h, 0), Vector3(h * 0.62, h * 0.40, h * 0.62), Color(0.82, 0.12, 0.08) if i % 2 == 0 else Color(0.60, 0.34, 0.16), 10, 6)
				if i % 2 == 0:
					for k in 6:
						var a := TAU * k / 6.0 + i
						b.ball("paint", p + Vector3(cos(a) * h * 0.40, h * 1.30, sin(a) * h * 0.40), Vector3.ONE * h * 0.075, Color(0.98, 0.97, 0.93), 5, 3)
		"cabbage":                                    # грядка капусти — для зайця
			for i in 6:
				var c := Vector3((i % 3 - 1) * 0.62, 0.02, (i / 3) * 0.62 - 0.3)
				b.ball("paint", c + Vector3(0, 0.13, 0), Vector3(0.17, 0.16, 0.17), Color(0.62, 0.78, 0.42), 10, 6)
				for k in 7:
					var a := TAU * k / 7.0
					b.ball("paint", c + Vector3(cos(a) * 0.17, 0.09, sin(a) * 0.17), Vector3(0.13, 0.11, 0.13), Color(0.40, 0.62, 0.30).darkened(0.08 * (k % 2)), 7, 5)
			b.box("clay", Vector3(0, -0.02, 0), Vector3(2.1, 0.10, 1.4), Color(0.62, 0.55, 0.50))
		"rocks":
			for q in [[0.0, 0.0, 0.62], [0.75, 0.25, 0.38], [-0.6, 0.35, 0.30], [0.35, -0.5, 0.22]]:
				var r := float(q[2])
				b.ball("stone", Vector3(q[0], r * 0.35, q[1]), Vector3(r * 1.2, r * 0.85, r), Color.WHITE.darkened(0.1 * r), 9, 6)
				b.ball("paint", Vector3(q[0], r * 0.98, q[1]), Vector3(r * 0.7, r * 0.22, r * 0.6), Color(0.38, 0.50, 0.18), 8, 4)
	_meshes["corner_" + kind] = b.done()
	return _meshes["corner_" + kind]


static func add_corners(root: Node3D, pl: Dictionary, objects: Array) -> void:
	## Свій куточок біля кожної зустрічі: зайцеві — грядка капусти, ведмедеві — повалене дерево й гриби, вовкові — каміння, лисиці — пеньок.
	if not _green(pl["kind"]) or (pl["room"] as Rect2).has_area():
		return
	var sets := {"rabbit": ["cabbage", "stump"], "bear": ["log", "mushrooms", "stump"], "wolf": ["rocks", "log"], "fox": ["stump", "mushrooms"],
		"hedgehog": ["mushrooms", "stump"], "frog": ["rocks"], "mouse": ["mushrooms"], "goat": ["cabbage"], "deer": ["log"], "squirrel": ["stump", "mushrooms"]}
	for o in objects:
		if not str(o.get("role", "")) in ["npc", "enemy", "boss"]:
			continue
		var list: Array = sets.get(Props.animal_kind(str(o.get("kind", ""))), []) if str(o.get("shape", "")) == "animal" else []
		var p := Vector2(Props.pos_of(o).x, Props.pos_of(o).z)
		var c := closest(p, pl["paths"])
		var out := (p - c).normalized() if p.distance_to(c) > 0.1 else Vector2(1, 0)
		var side := Vector2(-out.y, out.x)
		for i in list.size():
			var q: Vector2 = p + out * (2.0 + 0.5 * i) + side * [-1.3, 1.7, -3.2][i]
			if path_dist(q, pl["paths"]) < 1.3 or _busy(q, pl["blocked"].filter(func(r): return not (r as Rect2).has_point(p)), 0.4):
				continue
			var mi := MeshInstance3D.new()
			mi.mesh = _corner_mesh(list[i])
			mi.position = Vector3(q.x, height(pl, q.x, q.y), q.y)
			mi.rotation.y = atan2(-out.x, -out.y) + [0.3, -0.5, 0.9][i]
			root.add_child(mi)


static func add_neighbours(root: Node3D, pl: Dictionary) -> void:
	## Село на обрії: кілька хат із тинами за межами гри (тільки сільські рівні).
	_around(root, pl)
	if not pl["kind"] in ["village", "home"] or str((pl["look"] as Dictionary).get("culture", "ua")) != "ua":
		return
	var rng := RandomNumberGenerator.new()
	rng.seed = 17
	var play: Rect2 = pl["play"]
	var spots := []
	for i in 60:
		if spots.size() >= 6:
			break
		var a := rng.randf() * TAU
		var q := play.get_center() + Vector2(cos(a) * (play.size.x * 0.5 + rng.randf_range(20, 44)), sin(a) * (play.size.y * 0.5 + rng.randf_range(20, 44)))
		if path_dist(q, pl["paths"]) < 9.0 or _zone_at(pl, q) == "forest":
			continue
		var bad := false
		for s in spots:
			if s.distance_to(q) < 15.0:
				bad = true
		if bad:
			continue
		spots.append(q)
		var size := Vector3(rng.randf_range(6.0, 8.0), rng.randf_range(4.2, 4.8), rng.randf_range(4.4, 5.2))
		var y := 1e9
		for cx in [-0.5, 0.5]:
			for cz in [-0.5, 0.5]:
				y = minf(y, height(pl, q.x + cx * size.x, q.y + cz * size.z))
		var mi := MeshInstance3D.new()
		mi.mesh = house_mesh(Vector3(7.0, 4.5, 4.8), "khata")
		mi.position = Vector3(q.x, y + 2.2, q.y)
		var to := play.get_center() - q
		mi.rotation.y = atan2(-to.x, -to.y) + rng.randf_range(-0.4, 0.4)
		root.add_child(mi)


static func _stand(root: Node3D, pl: Dictionary, a: Dictionary, q: Vector2, yaw: float, k: float, sink := 0.15) -> void:
	## Ставить виліплену споруду на землю (на схилі — за найнижчим кутом, щоб не висіла).
	var dim: Array = a["dim"]
	var y := 1e9
	var hw := Vector2(float(dim[0]), float(dim[2])) * 0.5 * k
	for cx in [-1.0, 0.0, 1.0]:
		for cz in [-1.0, 0.0, 1.0]:
			y = minf(y, height(pl, q.x + cx * hw.x, q.y + cz * hw.y))
	var n: Node3D = Props.sculpted(str(a["file"]), float(dim[1]) * k, 0.0)
	pl["blocked"].append(Rect2(q - Vector2(hw.x, hw.y), Vector2(hw.x, hw.y) * 2.0).grow(0.4))
	if n:
		n.position = Vector3(q.x, y - sink, q.y)
		n.rotation.y = yaw
		for mi in n.find_children("*", "MeshInstance3D", true, false):
			(mi as MeshInstance3D).visibility_range_end = 0.0
		root.add_child(n)
		if rect_dist(q, pl["play"]) < 26.0 and hw.x > 0.8:         # крізь будинок поруч із грою не пройти
			var body := StaticBody3D.new()
			var cs := CollisionShape3D.new()
			var bs := BoxShape3D.new()
			bs.size = Vector3(hw.x * 1.9, float(dim[1]) * k, hw.y * 1.9)
			cs.shape = bs
			cs.position.y = float(dim[1]) * k * 0.5
			body.add_child(cs)
			n.add_child(body)


static func _around(root: Node3D, pl: Dictionary) -> void:
	## Що видно довкола: міська вулиця, кораблі в морі, замок на пагорбі, хати казкового села, планета в небі.
	var list = (pl["look"] as Dictionary).get("around", [])
	if typeof(list) != TYPE_ARRAY or (list as Array).is_empty():
		return
	var by := {}
	for a in list:
		if typeof(a) == TYPE_DICTIONARY and a.has("file"):
			by[str(a.get("kind", ""))] = a
	var rng := RandomNumberGenerator.new()
	rng.seed = 23
	var play: Rect2 = pl["play"]
	var c := play.get_center()
	var taken := []
	if pl["kind"] == "city":                              # будинки вздовж вулиці з обох боків, ліхтарі на тротуарі
		var kinds := by.keys().filter(func(k): return str(k).begins_with("city"))
		var main: Array = (pl["paths"] as Array).filter(func(s): return float(s[2]) > 0.56)
		for row in 2:
			for s in main:
				var a: Vector2 = s[0]
				var b: Vector2 = s[1]
				var d := (b - a).normalized()
				var side := Vector2(-d.y, d.x)
				var t := 0.0
				while t < a.distance_to(b):
					for sg in [-1.0, 1.0]:
						var ad: Dictionary = by[kinds[rng.randi() % kinds.size()]] if not kinds.is_empty() else {}
						if ad.is_empty():
							continue
						var w := float(ad["dim"][0])
						var dp := float(ad["dim"][2])
						var q: Vector2 = a + d * t + side * sg * (float(s[2]) + 7.2 + dp * 0.5 + row * 15.0)
						var r := Rect2(q - Vector2(w, w) * 0.5, Vector2(w, w)).grow(0.7)
						var hero: Vector3 = pl["hero"]
						var bad := path_dist(q, pl["paths"]) < dp * 0.5 + 3.4 or q.distance_to(Vector2(hero.x, hero.z)) < 9.5
						for o in taken + pl["blocked"]:
							bad = bad or (o as Rect2).intersects(r)
						if not bad:
							taken.append(r)
							_stand(root, pl, ad, q, atan2(side.x * sg, side.y * sg), 1.0)
					t += 3.0
		if by.has("lamp"):
			for s in main:
				var ln := (s[0] as Vector2).distance_to(s[1])
				for i in int(ln / 11.0) + 1:
					for sg in [-1.0, 1.0]:
						var d2: Vector2 = ((s[1] as Vector2) - s[0]).normalized()
						var q: Vector2 = s[0] + d2 * (i * 11.0 + (0.0 if sg > 0.0 else 5.5)) + Vector2(-d2.y, d2.x) * sg * (float(s[2]) + 0.75)
						if path_dist(q, pl["paths"]) > 0.4 and not _busy(q, pl["blocked"], 0.4):
							_stand(root, pl, by["lamp"], q, 0.0, 1.0, 0.0)
		return
	if by.has("cottage"):
		for i in 70:
			if taken.size() >= 7:
				break
			var a := rng.randf() * TAU
			var q := c + Vector2(cos(a) * (play.size.x * 0.5 + rng.randf_range(16, 40)), sin(a) * (play.size.y * 0.5 + rng.randf_range(16, 40)))
			var r := Rect2(q - Vector2(6, 6), Vector2(12, 12))
			if path_dist(q, pl["paths"]) < 9.0 or _zone_at(pl, q) == "forest" or taken.any(func(o): return (o as Rect2).intersects(r)):
				continue
			taken.append(r)
			var to := c - q
			_stand(root, pl, by["cottage"], q, atan2(-to.x, -to.y) + rng.randf_range(-0.5, 0.5), 1.0)
	var goal: Vector3 = pl["goals"][0] if not (pl["goals"] as Array).is_empty() else Vector3(0, 0, -40)
	var fwd := (Vector2(goal.x, goal.z) - Vector2(pl["hero"].x, pl["hero"].z)).normalized()
	var perp := Vector2(-fwd.y, fwd.x)
	var end := Vector2(goal.x, goal.z)
	if by.has("castle"):                                  # замок видно з усієї дороги — за ціллю, на пагорбі
		_stand(root, pl, by["castle"], end + fwd * 62.0 + perp * 16.0, atan2(fwd.x, fwd.y), 2.3, 0.6)
	if by.has("ship"):
		for q in [[end + fwd * 46.0 + perp * 20.0, 0.9], [c + perp * (play.size.x * 0.5 + 52.0), 2.2], [c - perp * (play.size.x * 0.5 + 64.0) + fwd * 20.0, -0.7]]:
			var sh: Node3D = Props.sculpted(str(by["ship"]["file"]), float(by["ship"]["dim"][1]) * 1.25, 0.0)
			if sh:
				sh.position = Vector3(q[0].x, -1.5, q[0].y)
				sh.rotation.y = q[1]
				root.add_child(sh)
	for k in [["dome", 24.0, 1.0], ["dome", -34.0, 1.4], ["rocket", -20.0, 1.3], ["tent", 17.0, 1.2], ["tent", -21.0, 1.3], ["pyramid", 74.0, 2.6], ["pyramid", -98.0, 3.4]]:
		if by.has(k[0]):
			var far := absf(k[1]) > 50.0
			var q: Vector2 = c + perp * (signf(k[1]) * play.size.x * 0.5 + k[1]) + fwd * (play.size.y * 0.5 + 30.0 if far else rng.randf_range(-0.3, 0.3) * play.size.y)
			_stand(root, pl, by[k[0]], q, atan2(-(c - q).x, -(c - q).y), k[2], 0.4)
	if by.has("planet"):
		var pn: Node3D = Props.sculpted(str(by["planet"]["file"]), 70.0, 0.0)
		if pn:
			var q := c + fwd * 420.0 - perp * 190.0
			pn.position = Vector3(q.x, 90.0, q.y)
			for mi in pn.find_children("*", "MeshInstance3D", true, false):
				(mi as MeshInstance3D).visibility_range_end = 0.0
				(mi as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			root.add_child(pn)


static func _sea(pl: Dictionary) -> MeshInstance3D:
	var wv := fx_num(pl["look"], "waves", 0.0)
	var mi := MeshInstance3D.new()
	mi.name = "Sea"
	mi.mesh = _water_mesh(Vector2(1400, 1400), 1.6 if wv > 0.0 else 0.0, (pl["play"] as Rect2).size * 0.5 + Vector2(45, 45))
	mi.material_override = _shader_mat(WATER_SHADER, {"noise": tex("noise"), "tint": Color(0.05, 0.36, 0.46), "half_size": Vector2(700, 700), "wave": wv * 0.75, "span": 14.0,
		"calm": Vector4((pl["play"] as Rect2).position.x, (pl["play"] as Rect2).position.y, (pl["play"] as Rect2).end.x, (pl["play"] as Rect2).end.y)})
	mi.position = Vector3((pl["play"] as Rect2).get_center().x, -0.55, (pl["play"] as Rect2).get_center().y)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi


static func _water_mesh(size: Vector2, step: float, near: Vector2) -> Mesh:
	## Сітка води: біля гри густа (щоб хвилі були плавні), далі — дедалі рідша.
	if step <= 0.0:
		var pm := PlaneMesh.new()
		pm.size = size
		return pm
	var ax := func(half: float, close: float) -> PackedFloat32Array:
		var side := PackedFloat32Array([0.0])
		var x := 0.0
		var st := step
		while x < half:
			if x > close:
				st *= 1.22
			x = minf(x + st, half)
			side.append(x)
		var out := PackedFloat32Array()
		for i in range(side.size() - 1, 0, -1):
			out.append(-side[i])
		out.append_array(side)
		return out
	var xs: PackedFloat32Array = ax.call(size.x * 0.5, minf(near.x, 110.0))
	var zs: PackedFloat32Array = ax.call(size.y * 0.5, minf(near.y, 110.0))
	var v := PackedVector3Array()
	var idx := PackedInt32Array()
	var nx := xs.size()
	for z in zs:
		for x in xs:
			v.append(Vector3(x, 0, z))
	for j in zs.size() - 1:
		for i in nx - 1:
			var a := j * nx + i
			idx.append_array(PackedInt32Array([a, a + 1, a + nx, a + 1, a + nx + 1, a + nx]))
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	var nn := PackedVector3Array()
	nn.resize(v.size())
	nn.fill(Vector3.UP)
	arr[Mesh.ARRAY_NORMAL] = nn
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = AABB(Vector3(-size.x * 0.5, -1, -size.y * 0.5), Vector3(size.x, 2, size.y))
	return m


# ------------------------------------------------------------------ палітра прийомів (core/palette.py)
static var fx_now := {}                 # палітра рівня, який зараз будуємо (воді й вітру)


static func fx_of(look) -> Dictionary:
	var f = (look as Dictionary).get("fx", {}) if typeof(look) == TYPE_DICTIONARY else {}
	return f if typeof(f) == TYPE_DICTIONARY else {}


static func fx_num(look, key: String, def: float) -> float:
	var v = fx_of(look).get(key, def)
	return clampf(float(v), 0.0, 1.0) if typeof(v) in [TYPE_FLOAT, TYPE_INT] else def


static func _sky_set(sky: ProceduralSkyMaterial, top: Color, hor: Color) -> void:
	sky.sky_top_color = top
	sky.sky_horizon_color = hor
	sky.ground_horizon_color = hor


static func palette(env: Environment, sky: ProceduralSkyMaterial, sun: DirectionalLight3D, lv: Dictionary, strong: bool, still := true) -> void:
	## Виконує команди палітри, що стосуються світла, повітря й кольору. still = false — день змінюється сам (day_cycle).
	var fx := fx_of(lv.get("look", {}))
	if fx.is_empty():
		return
	var look: Dictionary = lv["look"]
	var kind := str(look.get("world", ""))
	var own := kind in ["space", "cave", "underwater"]
	var hue := Color(1, 1, 1)                 # чим підфарбувати повітря
	if not own and still:
		sun.directional_shadow_blend_splits = true       # низьке сонце: без сходинок і смуг у тінях
		sun.shadow_normal_bias = 2.2
		match str(fx.get("light", "day")):
			"morning":
				_sky_set(sky, Color(0.26, 0.48, 0.80), Color(0.95, 0.86, 0.74))
				sun.rotation_degrees = Vector3(-24, -58, 0)
				sun.light_color = Color(1.0, 0.86, 0.66)
				sun.light_energy = 1.35
				env.ambient_light_color = Color(0.74, 0.78, 0.92)
				env.fog_light_color = Color(0.93, 0.87, 0.80)
			"dawn":
				_sky_set(sky, Color(0.30, 0.38, 0.68), Color(1.0, 0.70, 0.52))
				sky.sky_curve = 0.22
				sun.rotation_degrees = Vector3(-11, -150, 0)
				sun.light_color = Color(1.0, 0.70, 0.46)
				sun.light_energy = 1.35
				env.ambient_light_color = Color(0.70, 0.68, 0.88)
				env.ambient_light_energy = 0.62
				env.fog_light_color = Color(0.96, 0.74, 0.64)
			"sunset":
				_sky_set(sky, Color(0.27, 0.26, 0.55), Color(1.0, 0.56, 0.32))
				sky.sky_curve = 0.25
				sun.rotation_degrees = Vector3(-10, -160, 0)
				sun.light_color = Color(1.0, 0.60, 0.34)
				sun.light_energy = 1.5
				env.ambient_light_color = Color(0.72, 0.62, 0.80)
				env.ambient_light_energy = 0.62
				env.fog_light_color = Color(0.92, 0.60, 0.48)
			"overcast":
				_sky_set(sky, Color(0.52, 0.58, 0.66), Color(0.78, 0.81, 0.84))
				sun.light_color = Color(0.92, 0.95, 1.0)
				sun.light_energy = 0.75
				sun.shadow_blur = 2.5
				env.ambient_light_color = Color(0.78, 0.82, 0.88)
				env.ambient_light_energy = 0.80
				env.fog_light_color = Color(0.76, 0.80, 0.83)
			"storm":
				_sky_set(sky, Color(0.17, 0.21, 0.28), Color(0.46, 0.51, 0.55))
				sun.rotation_degrees = Vector3(-30, -70, 0)
				sun.light_color = Color(0.86, 0.92, 1.0)
				sun.light_energy = 0.75
				env.ambient_light_color = Color(0.60, 0.68, 0.80)
				env.ambient_light_energy = 0.70
				env.fog_light_color = Color(0.42, 0.48, 0.54)
			"moon":
				_sky_set(sky, Color(0.025, 0.045, 0.13), Color(0.13, 0.19, 0.34))
				sky.sky_cover = tex("stars")
				sun.rotation_degrees = Vector3(-34, -130, 0)
				sun.light_color = Color(0.62, 0.74, 1.0)
				sun.light_energy = 0.85
				env.ambient_light_color = Color(0.42, 0.52, 0.82)
				env.ambient_light_energy = 0.62
				env.fog_light_color = Color(0.11, 0.17, 0.31)
			_:
				hue = Color(0, 0, 0, 0)
		if hue.a > 0.0:
			for k in ["sky", "horizon", "fog"]:       # колір неба, якого вимагає твір, головніший за пору дня
				if look.has(k):
					var c := Color.from_string(str(look[k]), Color.WHITE)
					if k == "sky":
						sky.sky_top_color = c
					elif k == "horizon":
						sky.sky_horizon_color = c
						sky.ground_horizon_color = c
					else:
						env.fog_light_color = c
		if str(fx.get("light", "")) != "moon":
			var cl := fx_num(look, "clouds", 0.5)
			sky.sky_cover_modulate = Color(1, 1, 1) * (cl * 1.7 * (0.45 if str(fx.get("light", "")) in ["storm", "sunset", "dawn"] else 1.0))
	var haze := fx_num(look, "haze", 0.25)
	if kind != "space" and fx.has("haze"):
		env.fog_enabled = true
		env.fog_density = (env.fog_density if own else 0.0006) + (0.0 if own else haze * haze * 0.011)
		env.fog_aerial_perspective = 0.2 + haze * 0.5
		env.fog_sun_scatter = 0.05 + haze * 0.25
	var rays := fx_num(look, "rays", 0.0)
	env.volumetric_fog_enabled = strong and rays > 0.05
	if env.volumetric_fog_enabled:
		env.volumetric_fog_density = 0.004 + rays * 0.014
		env.volumetric_fog_albedo = env.fog_light_color.lerp(Color.WHITE, 0.4)
		env.volumetric_fog_anisotropy = 0.65
		env.volumetric_fog_length = 70.0
		env.volumetric_fog_ambient_inject = 0.15
		env.volumetric_fog_sky_affect = 0.0
		sun.light_volumetric_fog_energy = 1.0 + rays * 2.0
	env.ssr_enabled = strong and fx_num(look, "wet", 0.0) > 0.3
	match str(fx.get("grade", "natural")):
		"vivid":
			env.adjustment_saturation = 1.26
			env.adjustment_contrast = 1.08
		"fairy":
			env.adjustment_saturation = 1.18
			env.adjustment_contrast = 1.0
			env.adjustment_brightness = 1.03
			env.glow_intensity = 0.65
			env.glow_bloom = 0.08
		"warm":
			sun.light_color = sun.light_color.lerp(Color(1.0, 0.78, 0.50), 0.35)
			env.ambient_light_color = env.ambient_light_color.lerp(Color(1.0, 0.86, 0.70), 0.35)
		"cold":
			sun.light_color = sun.light_color.lerp(Color(0.72, 0.86, 1.0), 0.40)
			env.ambient_light_color = env.ambient_light_color.lerp(Color(0.62, 0.78, 1.0), 0.40)
			env.adjustment_saturation = 1.0
		"gloomy":
			env.adjustment_saturation = 0.78
			env.adjustment_contrast = 1.08
			env.adjustment_brightness = 0.95


static func air(look, weak: bool) -> CPUParticles3D:
	## Дрібне життя в повітрі довкола героя: порошинки, листя, світлячки… null — нічого.
	var kind := str(fx_of(look).get("air", "none"))
	var set: Dictionary = {
		"dust": [70, 0.035, Color(1.0, 0.95, 0.80, 0.55), Vector3(0.10, 0.02, 0.05), 7.0, 0.6],
		"leaves": [34, 0.17, Color(0.86, 0.55, 0.16, 1.0), Vector3(0.9, -0.75, 0.3), 9.0, 0.0],
		"petals": [48, 0.10, Color(1.0, 0.80, 0.86, 1.0), Vector3(0.6, -0.55, 0.2), 10.0, 0.0],
		"fireflies": [46, 0.075, Color(0.85, 1.0, 0.35, 0.95), Vector3(0.05, 0.05, 0.05), 6.0, 3.0],
		"embers": [60, 0.055, Color(1.0, 0.50, 0.14, 0.95), Vector3(0.15, 0.9, 0.05), 5.0, 3.0],
		"bubbles": [44, 0.10, Color(0.80, 0.97, 1.0, 0.45), Vector3(0.02, 0.8, 0.02), 7.0, 0.3],
		"magic": [64, 0.06, Color(0.85, 0.72, 1.0, 0.95), Vector3(0.0, 0.25, 0.0), 5.0, 3.0]}
	if not set.has(kind):
		return null
	var d: Array = set[kind]
	var p := CPUParticles3D.new()
	p.name = "AirFx"
	p.amount = int(d[0]) / (2 if weak else 1)
	p.lifetime = d[4]
	p.preprocess = d[4]
	p.local_coords = false
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(11, 2.6, 11)
	p.direction = (d[3] as Vector3).normalized()
	p.spread = 40.0
	p.gravity = Vector3.ZERO
	p.initial_velocity_min = (d[3] as Vector3).length() * 0.6
	p.initial_velocity_max = (d[3] as Vector3).length() * 1.4
	p.angular_velocity_min = -90.0
	p.angular_velocity_max = 90.0
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.3
	var fade := Curve.new()                       # з'являється й тане, а не блимає
	fade.add_point(Vector2(0.0, 0.0))
	fade.add_point(Vector2(0.2, 1.0))
	fade.add_point(Vector2(0.8, 1.0))
	fade.add_point(Vector2(1.0, 0.0))
	p.scale_amount_curve = fade
	var mat := StandardMaterial3D.new()
	mat.albedo_color = d[2]
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	if kind in ["leaves", "petals"]:
		var leaf := PrismMesh.new()
		leaf.size = Vector3(float(d[1]) * 0.7, float(d[1]), 0.004)
		mat.vertex_color_use_as_albedo = true
		p.mesh = leaf
		p.particle_flag_rotate_y = true
		p.angle_max = 360.0
		p.hue_variation_min = -0.06
		p.hue_variation_max = 0.06
	else:
		var ball := SphereMesh.new()
		ball.radius = float(d[1]) * 0.5
		ball.height = float(d[1])
		ball.radial_segments = 6
		ball.rings = 3
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		if float(d[5]) > 1.0:                     # світиться
			mat.albedo_color = Color(d[2].r * d[5], d[2].g * d[5], d[2].b * d[5], d[2].a)
		p.mesh = ball
	p.mesh.surface_set_material(0, mat)
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return p


static func mood(env: Environment, sky: ProceduralSkyMaterial, sun: DirectionalLight3D, lv: Dictionary) -> bool:
	## Небо, світло й повітря світу. true — небо цього світу особливе (космос, печера, дно) і «день» його не міняє.
	light(env, sky, sun)
	var own := true
	match str(lv.get("scatter", "")):
		"space":
			sky.sky_top_color = Color(0.004, 0.005, 0.015)
			sky.sky_horizon_color = Color(0.03, 0.03, 0.08)
			sky.ground_horizon_color = Color(0.03, 0.03, 0.08)
			sky.sky_cover = tex("stars")
			sky.sky_cover_modulate = Color.WHITE
			env.fog_enabled = false
			env.ambient_light_color = Color(0.45, 0.50, 0.72)
			env.ambient_light_energy = 0.45
			sun.light_color = Color(1.0, 0.97, 0.92)
			sun.light_energy = 1.9
		"cave":
			sky.sky_top_color = Color(0.015, 0.012, 0.025)
			sky.sky_horizon_color = Color(0.07, 0.05, 0.11)
			sky.ground_horizon_color = Color(0.07, 0.05, 0.11)
			sky.sky_cover = null
			env.fog_light_color = Color(0.10, 0.08, 0.17)
			env.fog_density = 0.016
			env.fog_sky_affect = 1.0
			env.ambient_light_color = Color(0.58, 0.55, 0.80)
			env.ambient_light_energy = 0.95
			env.glow_intensity = 0.8
			sun.light_color = Color(1.0, 0.82, 0.62)
			sun.light_energy = 1.05
			sun.rotation_degrees = Vector3(-62, -30, 0)
		"underwater":
			sky.sky_top_color = Color(0.10, 0.48, 0.62)
			sky.sky_horizon_color = Color(0.03, 0.24, 0.38)
			sky.ground_horizon_color = Color(0.03, 0.24, 0.38)
			sky.sky_cover = null
			env.fog_light_color = Color(0.05, 0.32, 0.45)
			env.fog_density = 0.012
			env.fog_sky_affect = 0.7
			env.ambient_light_color = Color(0.50, 0.75, 0.88)
			env.ambient_light_energy = 0.55
			sun.light_color = Color(0.70, 0.95, 0.95)
			sun.light_energy = 1.0
			sun.rotation_degrees = Vector3(-75, -30, 0)
		"desert":
			own = false
			sky.sky_top_color = Color(0.20, 0.47, 0.80)
			sky.sky_horizon_color = Color(0.95, 0.86, 0.70)
			sky.ground_horizon_color = Color(0.95, 0.86, 0.70)
			sky.sky_cover_modulate = Color(0.35, 0.35, 0.35)
			env.fog_light_color = Color(0.95, 0.85, 0.68)
			sun.light_energy = 1.6
			sun.light_color = Color(1.0, 0.90, 0.72)
		"swamp":
			own = false
			sky.sky_top_color = Color(0.33, 0.40, 0.40)
			sky.sky_horizon_color = Color(0.62, 0.66, 0.54)
			sky.ground_horizon_color = Color(0.62, 0.66, 0.54)
			env.fog_light_color = Color(0.55, 0.60, 0.46)
			env.fog_density = 0.012
			sun.light_energy = 0.95
			env.adjustment_saturation = 0.95
		"winter":
			own = false
			sky.sky_top_color = Color(0.36, 0.55, 0.80)
			sky.sky_horizon_color = Color(0.86, 0.90, 0.95)
			sky.ground_horizon_color = Color(0.86, 0.90, 0.95)
			env.fog_light_color = Color(0.84, 0.89, 0.95)
			env.ambient_light_energy = 0.42
			sun.light_energy = 1.05
			sun.light_color = Color(1.0, 0.90, 0.78)
		_:
			own = false
	var look = lv.get("look", {})
	if typeof(look) == TYPE_DICTIONARY:
		if look.has("sky"):
			sky.sky_top_color = Color.from_string(str(look["sky"]), sky.sky_top_color)
			own = true
		if look.has("horizon"):
			sky.sky_horizon_color = Color.from_string(str(look["horizon"]), sky.sky_horizon_color)
			sky.ground_horizon_color = sky.sky_horizon_color
			env.fog_light_color = sky.sky_horizon_color
		if look.has("fog"):
			env.fog_light_color = Color.from_string(str(look["fog"]), env.fog_light_color)
	return own


# ------------------------------------------------------------------ усе разом
static func look_yaw(pl: Dictionary, p: Vector3) -> float:
	## Куди дивиться персонаж: на стежку, назустріч герою (обличчя фігур — у бік −Z).
	var c := closest(Vector2(p.x, p.z), (pl["paths"] as Array).filter(func(q): return float(q[2]) > 0.56))
	var hero: Vector3 = pl["hero"]
	var to := c + (Vector2(hero.x, hero.z) - c).limit_length(5.0) - Vector2(p.x, p.z)
	return atan2(-to.x, -to.y) if to.length() > 0.2 else 0.0


static func _gale(root: Node3D, k: float) -> void:
	## Сила вітру для трави й листя.
	for n in root.find_children("*", "GeometryInstance3D", true, false):
		var g := n as GeometryInstance3D
		var list := [g.material_override]
		var mesh: Mesh = (g as MeshInstance3D).mesh if g is MeshInstance3D else ((g as MultiMeshInstance3D).multimesh.mesh if g is MultiMeshInstance3D and (g as MultiMeshInstance3D).multimesh else null)
		if mesh:
			for i in mesh.get_surface_count():
				list.append(mesh.surface_get_material(i))
		for m in list:
			if m is ShaderMaterial and (m as ShaderMaterial).shader and "uniform float gale" in (m as ShaderMaterial).shader.code:
				(m as ShaderMaterial).set_shader_parameter("gale", k)


static func snow_cover(on: bool) -> void:
	## Узимку сніг лежить на дахах, тинах, криницях і на всьому, що виліпив скульптор (крім живих).
	Props.snow = 1.0 if on else 0.0
	for k in _mats:
		if _mats[k] is ShaderMaterial:
			(_mats[k] as ShaderMaterial).set_shader_parameter("snow", Props.snow)


static func build(lv: Dictionary, objects: Array, quality: int, detail: Texture2D = null) -> Dictionary:
	## Земля, рослини й село довкола рівня. Повертає {"node", "plan"}; висоту землі дає height(plan, x, z).
	var pl := plan(lv, objects)
	fx_now = fx_of(pl["look"])
	snow_cover(pl["kind"] == "winter")
	var root := Node3D.new()
	root.name = "World"
	var ground := make_ground(pl, detail)
	root.add_child(ground)
	add_neighbours(root, pl)                    # спершу споруди — тоді дерева не проростуть крізь будинки
	add_plants(root, pl, quality, ground)
	add_yards(root, pl)
	add_corners(root, pl, objects)
	if pl["kind"] == "sea":
		root.add_child(_sea(pl))
	if (pl["room"] as Rect2).has_area():
		root.add_child(_room_floor(pl["room"], pl["kind"], str(lv.get("room_kind", ""))))
	var wind := fx_num(pl["look"], "wind", 0.35)
	_gale(root, 0.35 + wind * 1.85 if wind > 0.0 else 0.0)
	return {"node": root, "plan": pl}


static func _room_floor(r: Rect2, kind := "village", room_kind := "") -> MeshInstance3D:
	## Підлога: у хаті — дошки й доріжка, у замку, печері й на арені — кам'яні плити, на станції — метал.
	## Яке приміщення, важливіше за світ довкола: арена в місті — не хата з килимом.
	kind = str({"arena": "castle", "castle": "castle", "space": "space", "modern": "desert", "cave": "cave"}.get(room_kind, kind if room_kind == "" else "village"))
	var dim := 0.45 if room_kind == "arena" else 0.0
	var b := Builder.new()
	if kind in ["castle", "cave", "space", "underwater", "desert"]:
		var nx := maxi(2, int(r.size.x / 1.1))
		var nz := maxi(2, int(r.size.y / 1.1))
		for i in nx:
			for j in nz:
				b.box("metal" if kind in ["space", "underwater"] else ("plaster" if kind == "desert" else "stone"), Vector3(r.position.x + (i + 0.5) * r.size.x / nx, 0.0, r.position.y + (j + 0.5) * r.size.y / nz),
					Vector3(r.size.x / nx - 0.03, 0.05, r.size.y / nz - 0.03), Color.WHITE.darkened(dim + 0.07 * float((i * 3 + j * 5) % 4)))
		var fm := MeshInstance3D.new()
		fm.mesh = b.done()
		return fm
	var n := maxi(2, int(r.size.x / 0.34))
	for i in n:
		var w := r.size.x / n
		b.box("wood", Vector3(r.position.x + (i + 0.5) * w, 0.0, r.get_center().y), Vector3(w - 0.012, 0.05, r.size.y), Color(1.35, 1.30, 1.22).darkened(0.05 * float((i * 7) % 5)))
	var c := r.get_center()
	var ln := minf(r.size.y * 0.6, 4.6)
	var rug := room_kind in ["", "house"]           # у каюті килима немає
	if rug:
		b.box("paint", Vector3(c.x, 0.03, c.y), Vector3(1.3, 0.012, ln), Color(0.72, 0.16, 0.15))
	for k in (7 if rug else 0):
		b.box("paint", Vector3(c.x, 0.033, c.y + (k - 3) * ln / 7.2), Vector3(1.3, 0.012, 0.10), [Color(0.95, 0.90, 0.78), Color(0.16, 0.18, 0.24), Color(0.90, 0.68, 0.22)][k % 3])
	var mi := MeshInstance3D.new()
	mi.name = "RoomFloor"
	mi.mesh = b.done()
	return mi


const FURNITURE := ["stove", "table", "bench", "jug", "chest", "window", "towel", "sack", "bed"]


static func make_furniture(kind: String, o: Dictionary) -> Node3D:
	## Начиння хати за розміром size, центр — у центрі об'єкта.
	var s: Vector3 = Props.size_of(o)
	var b := Builder.new()
	var y0 := -s.y * 0.5
	var red := Color(0.80, 0.16, 0.15)
	var linen := Color(0.97, 0.95, 0.90)
	match kind:
		"stove":                                      # піч: біла, з вогнем, комином і розписом
			var hb := s.y * 0.72
			var fz := s.z * 0.5
			b.box("plaster", Vector3(0, y0 + hb * 0.5, 0), Vector3(s.x, hb, s.z))
			b.box("plaster", Vector3(-s.x * 0.12, y0 + hb + s.y * 0.14, -s.z * 0.1), Vector3(s.x * 0.62, s.y * 0.30, s.z * 0.7))
			b.box("plaster", Vector3(-s.x * 0.12, y0 + s.y + 0.9, -s.z * 0.2), Vector3(s.x * 0.26, 2.0, s.z * 0.26))
			b.box("clay", Vector3(0, y0 + hb + 0.03, 0), Vector3(s.x + 0.08, 0.06, s.z + 0.08))
			b.box("clay", Vector3(0, y0 + 0.08, 0), Vector3(s.x + 0.06, 0.16, s.z + 0.06))
			b.box("paint", Vector3(0, y0 + hb * 0.52, fz + 0.005), Vector3(s.x * 0.33, s.x * 0.24, 0.03), Color(0.07, 0.04, 0.03))
			for i in 9:                                # арка челюстей
				var a := PI * i / 8.0
				b.box("clay", Vector3(cos(a) * s.x * 0.19, y0 + hb * 0.52 + sin(a) * s.x * 0.15, fz + 0.03), Vector3(0.12, 0.16, 0.08), Color.WHITE, Basis(Vector3.BACK, a))
			for i in 5:
				b.ball("fire", Vector3((i - 2) * s.x * 0.05, y0 + hb * 0.44 + 0.05 * float(i % 2), fz + 0.03), Vector3(0.05, 0.10 + 0.03 * float(i % 2), 0.03))
			for sx in [-1.0, 1.0]:                     # розпис: квіти обабіч
				var c := Vector3(sx * s.x * 0.35, y0 + hb * 0.62, fz + 0.012)
				b.tube("paint", c + Vector3(0, -0.26, 0), c, 0.012, 0.010, 4, Color(0.20, 0.45, 0.22))
				for i in 6:
					var a := TAU * i / 6.0
					b.ball("paint", c + Vector3(cos(a) * 0.075, sin(a) * 0.075, 0), Vector3(0.045, 0.045, 0.012), red, 6, 4)
				b.ball("paint", c, Vector3(0.04, 0.04, 0.02), Color(0.96, 0.78, 0.22), 6, 4)
				for lf in [-1.0, 1.0]:
					b.ball("paint", c + Vector3(lf * 0.06, -0.17, 0), Vector3(0.06, 0.028, 0.01), Color(0.22, 0.50, 0.26), 6, 4)
		"table", "bench", "bed":
			var th := 0.07 if kind == "table" else 0.055
			for i in 4:
				var wd := s.z / 4.0
				b.box("wood", Vector3(0, y0 + s.y - th * 0.5, (i - 1.5) * wd), Vector3(s.x, th, wd - 0.012), Color(1.25, 1.2, 1.1).darkened(0.06 * (i % 2)))
			for sx in [-1.0, 1.0]:
				var ex: float = sx * maxf(s.x * 0.5 - 0.12, 0.05)
				for sz in [-1.0, 1.0]:
					var lz: float = sz * maxf(s.z * 0.5 - 0.10, 0.05)
					b.tube("wood", Vector3(ex, y0, lz), Vector3(ex * 0.97, y0 + s.y - th, lz * 0.95), 0.045, 0.055, 7)
				b.box("wood", Vector3(ex, y0 + s.y * 0.35, 0), Vector3(0.05, 0.06, maxf(s.z - 0.2, 0.1)))
			for sz in [-1.0, 1.0]:
				b.box("wood", Vector3(0, y0 + s.y - th - 0.05, sz * (s.z * 0.5 - 0.08)), Vector3(maxf(s.x - 0.2, 0.1), 0.08, 0.03))
			if kind == "table":                        # рушник упоперек столу
				var tw := minf(0.55, s.x * 0.4)
				b.box("paint", Vector3(0, y0 + s.y + 0.004, 0), Vector3(tw, 0.008, s.z + 0.02), linen)
				for sz in [-1.0, 1.0]:
					b.box("paint", Vector3(0, y0 + s.y - 0.13, sz * (s.z * 0.5 + 0.012)), Vector3(tw, 0.27, 0.01), linen)
					for k in 2:
						b.box("paint", Vector3(0, y0 + s.y - 0.16 - k * 0.06, sz * (s.z * 0.5 + 0.016)), Vector3(tw, 0.025, 0.012), red)
			elif kind == "bed":
				b.ball("paint", Vector3(0, y0 + s.y + 0.06, 0), Vector3(s.x * 0.48, 0.13, s.z * 0.46), Color(0.62, 0.20, 0.22), 14, 6)
				b.ball("paint", Vector3(-s.x * 0.36, y0 + s.y + 0.17, 0), Vector3(s.x * 0.13, 0.12, s.z * 0.34), linen, 12, 6)
		"jug":
			var r := minf(s.x, s.z) * 0.5
			var pr := [[0.0, 0.62], [0.12, 0.80], [0.38, 1.0], [0.60, 0.80], [0.76, 0.50], [0.90, 0.56], [1.0, 0.66]]
			for q in pr.size() - 1:
				b.tube("pot", Vector3(0, y0 + s.y * float(pr[q][0]), 0), Vector3(0, y0 + s.y * float(pr[q + 1][0]), 0), r * float(pr[q][1]), r * float(pr[q + 1][1]), 14)
			b.tube("paint", Vector3(0, y0 + s.y * 0.40, 0), Vector3(0, y0 + s.y * 0.45, 0), r * 1.02, r * 0.98, 14, linen)
		"chest":
			var h0 := s.y * 0.68
			b.box("wood", Vector3(0, y0 + h0 * 0.5, 0), Vector3(s.x, h0, s.z))
			b.tube("wood", Vector3(-s.x * 0.51, y0 + h0, 0), Vector3(s.x * 0.51, y0 + h0, 0), minf(s.z * 0.5, s.y * 0.32), minf(s.z * 0.5, s.y * 0.32), 16, Color(1.15, 1.1, 1.0))
			for sx in [-0.36, 0.36]:
				b.box("paint", Vector3(sx * s.x, y0 + h0 * 0.5, 0), Vector3(0.05, h0 + 0.01, s.z + 0.02), Color(0.25, 0.24, 0.26))
			for sx in [-0.2, 0.2]:
				for i in 5:
					var a := TAU * i / 5.0
					b.ball("paint", Vector3(sx * s.x + cos(a) * 0.07, y0 + h0 * 0.5 + sin(a) * 0.07, s.z * 0.5 + 0.005), Vector3(0.04, 0.04, 0.012), red, 6, 4)
		"window":
			var flat := s.x < s.z
			for side in [0.0, PI]:
				_window(b, Vector3.ZERO, side + (PI * 0.5 if flat else 0.0), maxf(s.y * 0.85, 0.6), false)
		"towel":
			b.box("paint", Vector3.ZERO, s, linen)
			var zz := s.z > s.x
			for k in [-0.42, -0.34, 0.34, 0.42]:
				b.box("paint", Vector3(0, 0, k * s.z) if zz else Vector3(k * s.x, 0, 0), Vector3(s.x * 1.15, s.y * 1.01, 0.035) if zz else Vector3(0.035, s.y * 1.01, s.z * 1.15), red)
		"sack":
			b.ball("wicker", Vector3(0, y0 + s.y * 0.42, 0), Vector3(s.x * 0.52, s.y * 0.44, s.z * 0.52), Color(1.45, 1.40, 1.30), 14, 9)
			b.tube("wicker", Vector3(0, y0 + s.y * 0.76, 0), Vector3(0, y0 + s.y, 0), s.x * 0.17, s.x * 0.28, 10, Color(1.45, 1.40, 1.30))
			b.tube("paint", Vector3(0, y0 + s.y * 0.78, 0), Vector3(0, y0 + s.y * 0.83, 0), s.x * 0.19, s.x * 0.19, 10, red)
	var mi := MeshInstance3D.new()
	mi.mesh = b.done()
	var root := Node3D.new()
	root.add_child(mi)
	return root


static func make_solid(o: Dictionary) -> Node3D:
	## Коробка чи циліндр із матеріалом за назвою (стіна — побілка, лава — дерево): без розтягнутих картинок.
	var s: Vector3 = Props.size_of(o)
	var mat := str(o.get("mat", "wood"))
	var tint := Color.WHITE
	var b := Builder.new()
	if mat == "brick":
		mat = "clay"
		tint = Color(0.85, 0.62, 0.55)
	if str(o.get("shape", "box")) == "cylinder":
		b.tube("wood" if mat == "planks" else mat, Vector3(0, -s.y * 0.5, 0), Vector3(0, s.y * 0.5, 0), s.x * 0.5, s.x * 0.5, 16, tint)
	elif mat == "planks":
		var tall := s.y > 0.5
		var n := clampi(int((s.y if tall else minf(s.x, s.z)) / 0.24), 1, 14)
		for i in n:
			var k := (i + 0.5) / n - 0.5
			var c := Color(1.12, 1.08, 1.0).darkened(0.07 * float((i * 5) % 3))
			if tall:
				b.box("wood", Vector3(0, k * s.y, 0), Vector3(s.x, s.y / n - 0.014, s.z), c)
			elif s.x >= s.z:
				b.box("wood", Vector3(0, 0, k * s.z), Vector3(s.x, s.y, s.z / n - 0.012), c)
			else:
				b.box("wood", Vector3(k * s.x, 0, 0), Vector3(s.x / n - 0.012, s.y, s.z), c)
	else:
		b.box(mat, Vector3.ZERO, s, tint)
	var mi := MeshInstance3D.new()
	mi.mesh = b.done()
	var root := Node3D.new()
	root.add_child(mi)
	return root


static func water(o: Dictionary) -> MeshInstance3D:
	var size: Vector3 = Props.size_of(o)
	var small := minf(size.x, size.z)
	var wv := clampf(float(fx_now.get("waves", 0.0)) if typeof(fx_now.get("waves", 0.0)) in [TYPE_FLOAT, TYPE_INT] else 0.0, 0.0, 1.0)
	var span := clampf(small * 0.45, 1.2, 9.0)            # у ставку хвильки, у широкій річці — хвилі
	var mi := MeshInstance3D.new()
	mi.mesh = _water_mesh(Vector2(size.x, size.z), span / 7.0 if wv > 0.0 and small > 2.0 and maxf(size.x, size.z) < 200.0 else 0.0, Vector2(size.x, size.z) * 0.5)
	mi.material_override = _shader_mat(WATER_SHADER, {"noise": tex("noise"), "tint": Color(0.10, 0.30, 0.42), "half_size": Vector2(size.x, size.z) * 0.5, "wave": wv * minf(span * 0.028, 0.2) if small > 2.0 else 0.0, "span": span})
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi


static func light(env: Environment, sky: ProceduralSkyMaterial, sun: DirectionalLight3D) -> void:
	## Літній ранок: тепле сонце збоку, блакитні тіні, хмари, легкий серпанок удалині.
	sky.sky_top_color = Color(0.16, 0.40, 0.80)
	sky.sky_horizon_color = Color(0.70, 0.83, 0.93)
	sky.sky_curve = 0.12
	sky.ground_horizon_color = Color(0.70, 0.83, 0.93)
	sky.ground_bottom_color = Color(0.45, 0.52, 0.42)
	sky.sky_cover = tex("clouds")
	sky.sky_cover_modulate = Color(0.85, 0.85, 0.85)
	sky.sun_angle_max = 12.0
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.72, 0.79, 0.92)
	env.ambient_light_energy = 0.55
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure = 1.0
	env.tonemap_white = 2.2
	env.fog_enabled = true
	env.fog_light_color = Color(0.70, 0.82, 0.93)
	env.fog_light_energy = 0.9
	env.fog_density = 0.0017
	env.fog_sky_affect = 0.0
	env.fog_aerial_perspective = 0.35
	env.ssao_enabled = true
	env.ssao_radius = 1.2
	env.ssao_intensity = 1.6
	env.glow_enabled = true
	env.glow_intensity = 0.35
	env.glow_bloom = 0.03
	env.glow_hdr_threshold = 1.2
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.10
	env.adjustment_contrast = 1.04
	env.adjustment_brightness = 1.0
	sun.rotation_degrees = Vector3(-38, -52, 0)
	sun.light_energy = 1.45
	sun.light_color = Color(1.0, 0.93, 0.80)
	sun.shadow_enabled = true
	sun.shadow_blur = 1.0
	sun.shadow_bias = 0.04
	sun.directional_shadow_max_distance = 90.0
