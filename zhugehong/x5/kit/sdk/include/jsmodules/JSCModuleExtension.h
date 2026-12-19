#pragma once
#include <quickjs/quickjs.h>
extern "C" void registerCModuleLoader(const char *, JSModuleDef *(*)(JSContext *, const char *));
