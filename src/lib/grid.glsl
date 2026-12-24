// The upper right tile is beyond the circular shadow receiver range at
// resolutions >= 1024. Four by four slices of 32 x 32 blocks.
const ivec3 gridSize=ivec3(32,16,32);
const vec3 gridOffset=vec3(16.,8.,16.);
ivec2 gridPixel(ivec3 cell){
    return cell.xz+32*ivec2(cell.y%4,cell.y/4);
}
bool inGrid(ivec3 cell){
    return all(greaterThanEqual(cell,ivec3(0))) && all(lessThan(cell,gridSize));
}
vec3 gridPosition(vec3 eyeRelative){
    return eyeRelative+fract(cameraPosition)+gridOffset;
}
