
function _collectFalconEventIds(name, callback) {
  var evtList = $falcon.eventMap[name];
  if (evtList) {
    if (callback) {
      var index = evtList.findIndex(function (item) {
        return item.callback === callback || item.id === callback;
      });
      if (index !== -1) return [evtList[index].id];
    } else {
      return evtList.map(function (item) { return item.id; });
    }
  }
  return [];
}

class PageRes extends $falcon.Page {
  constructor() {
    super();
    this.falconOnTokens = [];
    this.timeoutTokens = new Set();
    this.intervalTokens = new Set();
  }
  on(name, callback) {
    var token = $falcon.on(name, callback);
    this.falconOnTokens.push([token, name]);
    return token;
  }
  off(name, callback) {
    var ids = new Set(_collectFalconEventIds(name, callback));
    this.falconOnTokens = this.falconOnTokens.filter(function (pair) {
      return !ids.has(pair[0]);
    });
    $falcon.off(name, callback);
  }
  setTimeout(func, ms) {
    var self = this;
    var token = setTimeout(function () { self.timeoutTokens.delete(token); func(); }, ms);
    this.timeoutTokens.add(token);
    return token;
  }
  setInterval(func, ms) {
    var token = setInterval(func, ms);
    this.intervalTokens.add(token);
    return token;
  }
  clearTimeout(token) { this.timeoutTokens.delete(token); clearTimeout(token); }
  clearInterval(token) { this.intervalTokens.delete(token); clearInterval(token); }
  release() {
    for (var i = 0; i < this.falconOnTokens.length; i++) {
      $falcon.off(this.falconOnTokens[i][1], this.falconOnTokens[i][0]);
    }
    this.falconOnTokens.length = 0;
    this.timeoutTokens.forEach(function (t) { clearTimeout(t); });
    this.intervalTokens.forEach(function (t) { clearInterval(t); });
    this.timeoutTokens.clear();
    this.intervalTokens.clear();
  }
}

class BasePage extends PageRes {
  onLoad(options) { super.onLoad(options); this.options = options || {}; }
  onNewOptions(options) { super.onNewOptions(options); this.options = options || {}; }
  onShow() { super.onShow(); if (this.$root && this.$root.onShow) this.$root.onShow(); }
  onHide() { super.onHide(); if (this.$root && this.$root.onHide) this.$root.onHide(); }
  onUnload() {
    try {
      super.onUnload();
      if (this.$root && this.$root.onUnload) this.$root.onUnload();
    } finally { this.release(); }
  }
  beforeVueInstantiate(Vue) {
    try {
      Vue.prototype.$workspace = globalThis.$workspace;
      Vue.prototype.$appid = globalThis.$appid;
    } catch (err) { console.warn('x5 basepage: ' + err); }
  }
}

class App extends $falcon.App {
  constructor() { super(); }
  onLaunch(options) {
    super.onLaunch(options);
    this.setViewPort(800);
    this.screenInfo = { renderWidth: 800, renderHeight: 254, designWidth: 800 };
    $falcon.useDefaultBasePageClass(BasePage);
  }
  onShow() { super.onShow(); }
  onHide() { super.onHide(); }
  onDestroy() { super.onDestroy(); }
}

try { globalThis['window'] = { requestAnimationFrame: requestAnimationFrame,
                              cancelAnimationFrame: cancelAnimationFrame }; } catch (e) {}
try { globalThis['process'] = { env: { NODE_ENV: 'production' } }; } catch (e) {}

var App$1 = App;
App$1.meta = {
  "pages": {
    "index": "pages/index/index.vue",
    "page": "pages/page/page.vue"
  },
  "options": { "style": { "lessPaths": ["styles"] } }
};
App$1.meta.name = 'X5 SDK Native Demo';
App$1.meta.version = '1.4.0';
App$1.meta.isSingleJsBundle = false;
$falcon.__AppClazz = App$1;
$falcon.__loadModuleDefault = async function (fileName) {
  if (App$1.__pages && App$1.__pages[fileName]) return App$1.__pages[fileName];
  try {
    var mod = await import('./' + fileName + '.js');
    return mod.default;
  } catch (e) {
    console.warn('x5 load page failed: ' + e.message);
  }
};