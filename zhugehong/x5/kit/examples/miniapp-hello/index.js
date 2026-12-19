import { hello, add } from 'x5demo';

var script = {
  name: 'index',
  data: function () {
    return { line1: 'loading...', line2: '', line3: '', ok: false };
  },
  created: function () {
    try {
      var h = hello();
      var s = add(19, 23);
      this.line1 = 'native hello(): ' + h;
      this.line2 = 'native add(19,23) = ' + s;
      this.line3 = 'module loaded OK';
      this.ok = true;
    } catch (e) {
      this.line1 = 'NATIVE CALL FAILED';
      this.line2 = 'err: ' + (e && e.message ? e.message : String(e));
      this.line3 = 'check /userdisk/miniapp/... host log';
    }
  }
};

var render = function () {
  var _vm = this;
  var _h = _vm.$createElement;
  var _c = _vm._self._c || _h;
  return _c('div', { staticClass: ['page'] }, [
    _c('text', { staticClass: ['title'] }, [_vm._v('X5 SDK native module demo')]),
    _c('text', { staticClass: ['line'] }, [_vm._v(_vm._s(_vm.line1))]),
    _c('text', { staticClass: ['line'] }, [_vm._v(_vm._s(_vm.line2))]),
    _c('text', { staticClass: ['line2'] }, [_vm._v(_vm._s(_vm.line3))])
  ]);
};

var style_0 = { "_": {
  "page": { "width": "800px", "height": "254px", "backgroundColor": "#101820", "paddingTop": "28px", "paddingLeft": "28px" },
  "title": { "fontSize": "30px", "color": "#7FD1FF", "lineHeight": "44px" },
  "line": { "fontSize": "24px", "color": "#FFFFFF", "lineHeight": "40px", "marginTop": "10px" },
  "line2": { "fontSize": "20px", "color": "#8FA3BA", "lineHeight": "32px", "marginTop": "6px" }
} };

var _exports = script;
_exports.render = render;
_exports.staticRenderFns = [];
_exports._compiled = true;
_exports._scopeId = 'data-v-x5demo1';
_exports.themes = {};
_exports.style = Object.assign({}, style_0['_']);
_exports.__file = 'src/pages/index/index.vue';

export { _exports as default };
