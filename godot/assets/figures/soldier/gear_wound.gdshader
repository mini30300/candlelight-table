// gear_wound.gdshader — ชุดเกราะตอนมีแผล (วัสดุของตัวเองบน hi/mid/lo): ผ้าขาดเหมือน body_wound.gdshader เกราะเป็นรอยบุบ
shader_type spatial;
render_mode unshaded, cull_back;

#define GEAR_WOUND
#include "gear_body.gdshaderinc"
