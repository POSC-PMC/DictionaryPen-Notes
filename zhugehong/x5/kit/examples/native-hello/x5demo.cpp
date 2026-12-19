#include <jsmodules/JSCModuleExtension.h>

static JSValue js_hello(JSContext *ctx, JSValueConst this_val, int argc, JSValueConst *argv) {
    return JS_NewString(ctx, "hello from x5 native module");
}
static JSValue js_add(JSContext *ctx, JSValueConst this_val, int argc, JSValueConst *argv) {
    int32_t a = 0, b = 0;
    if (argc < 2) return JS_ThrowTypeError(ctx, "add needs two arguments");
    if (JS_ToInt32(ctx, &a, argv[0]) || JS_ToInt32(ctx, &b, argv[1])) return JS_EXCEPTION;
    return JS_NewInt64(ctx, (int64_t)a + b);
}
static int mod_init(JSContext *ctx, JSModuleDef *m) {
    JS_SetModuleExport(ctx, m, "hello", JS_NewCFunction(ctx, js_hello, "hello", 0));
    JS_SetModuleExport(ctx, m, "add", JS_NewCFunction(ctx, js_add, "add", 2));
    return 0;
}
static JSModuleDef *mod_loader(JSContext *ctx, const char *module_name) {
    JSModuleDef *m = JS_NewCModule(ctx, module_name, mod_init);
    if (!m) return NULL;
    JS_AddModuleExport(ctx, m, "hello");
    JS_AddModuleExport(ctx, m, "add");
    return m;
}
extern "C" __attribute__((visibility("default"))) void custom_init_jsapis(void) {
    registerCModuleLoader("x5demo", mod_loader);
}
