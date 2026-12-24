out vec2 screenUV;
void main(){
    gl_Position=gl_ProjectionMatrix*(gl_ModelViewMatrix*gl_Vertex);
    screenUV=(gl_TextureMatrix[0]*gl_MultiTexCoord0).xy;
}
