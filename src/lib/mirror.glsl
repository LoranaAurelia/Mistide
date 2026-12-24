#ifndef MISTIDE_MIRROR
#define MISTIDE_MIRROR
// The lower-left sector is outside the circular terrain shadow range.
// Align the capture with camera yaw. Eye-relative coordinates put 0 at
// the eyes and retain sneaking, head pitch and the current limb pose.
uniform vec3 relativeEyePosition;
vec3 captureRight(){
    vec3 right=gbufferModelViewInverse[0].xyz;
    return unit(vec3(right.x,0.,right.z));
}
vec2 captureUV(vec3 eyeRelative){
    return vec2(.065,.070)+vec2(-dot(eyeRelative,captureRight()),eyeRelative.y+.64)*.05;
}
bool captureArea(vec2 uv){
    return all(greaterThan(uv,vec2(.011,.008))) && all(lessThan(uv,vec2(.119,.132)));
}
#endif
