const manifest = {"name":"Battle.net Helper"};
const API_VERSION = 3;
const internalAPIConnection = window.__DECKY_SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED_deckyLoaderAPIInit;
if (!internalAPIConnection) {
    throw new Error('[@decky/api]: Failed to connect to the loader as as the loader API was not initialized. This is likely a bug in Decky Loader.');
}
let api;
try {
    api = internalAPIConnection.connect(API_VERSION, manifest.name);
}
catch {
    api = internalAPIConnection.connect(1, manifest.name);
    console.warn(`[@decky/api] Requested API version ${API_VERSION} but the running loader only supports version 1. Some features may not work.`);
}
if (api._version != API_VERSION) {
    console.warn(`[@decky/api] Requested API version ${API_VERSION} but the running loader only supports version ${api._version}. Some features may not work.`);
}
const callable = api.callable;
const toaster = api.toaster;
const definePlugin = (fn) => {
    return (...args) => {
        return fn(...args);
    };
};

var DefaultContext = {
  color: undefined,
  size: undefined,
  className: undefined,
  style: undefined,
  attr: undefined
};
var IconContext = SP_REACT.createContext && /*#__PURE__*/SP_REACT.createContext(DefaultContext);

var _excluded = ["attr", "size", "title"];
function _objectWithoutProperties(e, t) { if (null == e) return {}; var o, r, i = _objectWithoutPropertiesLoose(e, t); if (Object.getOwnPropertySymbols) { var n = Object.getOwnPropertySymbols(e); for (r = 0; r < n.length; r++) o = n[r], -1 === t.indexOf(o) && {}.propertyIsEnumerable.call(e, o) && (i[o] = e[o]); } return i; }
function _objectWithoutPropertiesLoose(r, e) { if (null == r) return {}; var t = {}; for (var n in r) if ({}.hasOwnProperty.call(r, n)) { if (-1 !== e.indexOf(n)) continue; t[n] = r[n]; } return t; }
function _extends() { return _extends = Object.assign ? Object.assign.bind() : function (n) { for (var e = 1; e < arguments.length; e++) { var t = arguments[e]; for (var r in t) ({}).hasOwnProperty.call(t, r) && (n[r] = t[r]); } return n; }, _extends.apply(null, arguments); }
function ownKeys(e, r) { var t = Object.keys(e); if (Object.getOwnPropertySymbols) { var o = Object.getOwnPropertySymbols(e); r && (o = o.filter(function (r) { return Object.getOwnPropertyDescriptor(e, r).enumerable; })), t.push.apply(t, o); } return t; }
function _objectSpread(e) { for (var r = 1; r < arguments.length; r++) { var t = null != arguments[r] ? arguments[r] : {}; r % 2 ? ownKeys(Object(t), true).forEach(function (r) { _defineProperty(e, r, t[r]); }) : Object.getOwnPropertyDescriptors ? Object.defineProperties(e, Object.getOwnPropertyDescriptors(t)) : ownKeys(Object(t)).forEach(function (r) { Object.defineProperty(e, r, Object.getOwnPropertyDescriptor(t, r)); }); } return e; }
function _defineProperty(e, r, t) { return (r = _toPropertyKey(r)) in e ? Object.defineProperty(e, r, { value: t, enumerable: true, configurable: true, writable: true }) : e[r] = t, e; }
function _toPropertyKey(t) { var i = _toPrimitive(t, "string"); return "symbol" == typeof i ? i : i + ""; }
function _toPrimitive(t, r) { if ("object" != typeof t || !t) return t; var e = t[Symbol.toPrimitive]; if (void 0 !== e) { var i = e.call(t, r); if ("object" != typeof i) return i; throw new TypeError("@@toPrimitive must return a primitive value."); } return ("string" === r ? String : Number)(t); }
function Tree2Element(tree) {
  return tree && tree.map((node, i) => /*#__PURE__*/SP_REACT.createElement(node.tag, _objectSpread({
    key: i
  }, node.attr), Tree2Element(node.child)));
}
function GenIcon(data) {
  return props => /*#__PURE__*/SP_REACT.createElement(IconBase, _extends({
    attr: _objectSpread({}, data.attr)
  }, props), Tree2Element(data.child));
}
function IconBase(props) {
  var elem = conf => {
    var attr = props.attr,
      size = props.size,
      title = props.title,
      svgProps = _objectWithoutProperties(props, _excluded);
    var computedSize = size || conf.size || "1em";
    var className;
    if (conf.className) className = conf.className;
    if (props.className) className = (className ? className + " " : "") + props.className;
    return /*#__PURE__*/SP_REACT.createElement("svg", _extends({
      stroke: "currentColor",
      fill: "currentColor",
      strokeWidth: "0"
    }, conf.attr, attr, svgProps, {
      className: className,
      style: _objectSpread(_objectSpread({
        color: props.color || conf.color
      }, conf.style), props.style),
      height: computedSize,
      width: computedSize,
      xmlns: "http://www.w3.org/2000/svg"
    }), title && /*#__PURE__*/SP_REACT.createElement("title", null, title), props.children);
  };
  return IconContext !== undefined ? /*#__PURE__*/SP_REACT.createElement(IconContext.Consumer, null, conf => elem(conf)) : elem(DefaultContext);
}

// THIS FILE IS AUTO GENERATED
function FaGamepad (props) {
  return GenIcon({"attr":{"viewBox":"0 0 640 512"},"child":[{"tag":"path","attr":{"d":"M480.07 96H160a160 160 0 1 0 114.24 272h91.52A160 160 0 1 0 480.07 96zM248 268a12 12 0 0 1-12 12h-52v52a12 12 0 0 1-12 12h-24a12 12 0 0 1-12-12v-52H84a12 12 0 0 1-12-12v-24a12 12 0 0 1 12-12h52v-52a12 12 0 0 1 12-12h24a12 12 0 0 1 12 12v52h52a12 12 0 0 1 12 12zm216 76a40 40 0 1 1 40-40 40 40 0 0 1-40 40zm64-96a40 40 0 1 1 40-40 40 40 0 0 1-40 40z"},"child":[]}]})(props);
}

const checkUpdate = callable("check_update");
const installUpdate = callable("install_update");
const applyUpdate = callable("apply_update");
const getStatus = callable("get_status");
const launchBattlenet = callable("launch_battlenet");
const play = callable("play");
const closeLauncher = callable("close_launcher");
const setAutoClose = callable("set_auto_close");
const saveSample = callable("save_sample");
const setLaunchCommand = callable("set_launch_command");
const addGame = callable("add_game");
const removeGame = callable("remove_game");

const PATCH_TEXT = {
    up_to_date: "up to date",
    update_needed: "update needed",
    downloading: "downloading",
    unknown: "patch status unknown",
};
// Build numbers look like 202612211530 (year, month, day, hour, minute).
function formatBuild(build) {
    const s = String(build);
    if (s.length !== 12)
        return build ? `build ${s}` : "unknown (installed by hand)";
    return `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)} ${s.slice(8, 10)}:${s.slice(10, 12)}`;
}
function Content() {
    const [update, setUpdate] = SP_REACT.useState(null);
    const [busy, setBusy] = SP_REACT.useState(false);
    const [status, setStatus] = SP_REACT.useState(null);
    const [message, setMessage] = SP_REACT.useState(null);
    const [command, setCommand] = SP_REACT.useState("");
    const [commandLoaded, setCommandLoaded] = SP_REACT.useState(false);
    const [newName, setNewName] = SP_REACT.useState("");
    const [newCode, setNewCode] = SP_REACT.useState("");
    const [newProc, setNewProc] = SP_REACT.useState("");
    const refresh = SP_REACT.useCallback(async () => {
        const s = await getStatus();
        setStatus(s);
        if (!commandLoaded) {
            setCommand(s.launch_command);
            setCommandLoaded(true);
        }
    }, [commandLoaded]);
    SP_REACT.useEffect(() => {
        refresh();
        const id = setInterval(refresh, 3000);
        return () => clearInterval(id);
    }, [refresh]);
    const run = async (action) => {
        const result = await action();
        setMessage(typeof result === "string" ? result : null);
        if (typeof result === "string") {
            toaster.toast({ title: "Battle.net Helper", body: result });
        }
        refresh();
    };
    if (!status) {
        return SP_JSX.jsx(DFL.PanelSection, { title: "Battle.net Helper", children: "Loading..." });
    }
    // A saved update waiting to be applied, or a newer one waiting to be installed.
    const updateReady = status.installed_build > status.running_build;
    const installable = !!update?.update_available && (update.latest ?? 0) > status.installed_build;
    return (SP_JSX.jsxs(SP_JSX.Fragment, { children: [SP_JSX.jsxs(DFL.PanelSection, { title: "Battle.net", children: [status.error && SP_JSX.jsxs(DFL.PanelSectionRow, { children: ["Error: ", status.error] }), message && SP_JSX.jsx(DFL.PanelSectionRow, { children: message }), SP_JSX.jsxs(DFL.PanelSectionRow, { children: ["Launcher: ", status.launcher_running ? "running" : "not running"] }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { layout: "below", onClick: () => run(launchBattlenet), children: "Launch Battle.net" }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { layout: "below", onClick: () => run(closeLauncher), children: "Close launcher" }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ToggleField, { label: "Close launcher when a game starts", checked: status.auto_close, onChange: async (v) => {
                                await setAutoClose(v);
                                refresh();
                            } }) })] }), SP_JSX.jsx(DFL.PanelSection, { title: "Games", children: status.games.map((g) => (SP_JSX.jsxs(DFL.PanelSectionRow, { children: [SP_JSX.jsxs(DFL.ButtonItem, { layout: "below", description: `${g.running ? "running" : "not running"}, ${PATCH_TEXT[g.patch]}`, onClick: () => run(() => play(g.product_code)), children: ["Play ", g.name] }), g.custom && (SP_JSX.jsxs(DFL.ButtonItem, { layout: "below", onClick: async () => {
                                await removeGame(g.product_code);
                                refresh();
                            }, children: ["Remove ", g.name] }))] }, g.product_code))) }), SP_JSX.jsxs(DFL.PanelSection, { title: "Updates", children: [SP_JSX.jsxs(DFL.PanelSectionRow, { children: ["Running version: ", formatBuild(status.running_build)] }), updateReady && (SP_JSX.jsxs(SP_JSX.Fragment, { children: [SP_JSX.jsxs(DFL.PanelSectionRow, { children: ["Update ready: ", formatBuild(status.installed_build)] }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { layout: "below", disabled: busy, onClick: async () => {
                                        setBusy(true);
                                        const r = await applyUpdate();
                                        setUpdate(r);
                                        setBusy(false);
                                        toaster.toast({ title: "Battle.net Helper", body: r.message });
                                        refresh();
                                    }, children: "Apply update now" }) })] })), update && SP_JSX.jsx(DFL.PanelSectionRow, { children: update.message }), !updateReady && !installable && (SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { layout: "below", disabled: busy, onClick: async () => {
                                setBusy(true);
                                const r = await checkUpdate();
                                setUpdate(r);
                                setBusy(false);
                                toaster.toast({ title: "Battle.net Helper", body: r.message });
                            }, children: "Check for update" }) })), installable && (SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { layout: "below", disabled: busy, onClick: async () => {
                                setBusy(true);
                                const r = await installUpdate();
                                setUpdate(r);
                                setBusy(false);
                                toaster.toast({ title: "Battle.net Helper", body: r.message });
                            }, children: "Install update" }) }))] }), SP_JSX.jsxs(DFL.PanelSection, { title: "Settings", children: [SP_JSX.jsx(DFL.PanelSectionRow, { children: status.launch_command
                            ? "Using your launch command."
                            : status.shortcut
                                ? `Starts Battle.net with your Steam shortcut "${status.shortcut.name}"` +
                                    (status.shortcut.starts_a_game ? " (it also starts a game)." : ".")
                                : "No Battle.net shortcut found in Steam. Enter a launch command below." }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.TextField, { label: "Launch command (leave empty for automatic)", value: command, onChange: (e) => setCommand(e.target.value) }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { layout: "below", onClick: async () => {
                                await setLaunchCommand(command);
                                toaster.toast({ title: "Battle.net Helper", body: "Launch command saved" });
                                refresh();
                            }, children: "Save launch command" }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.TextField, { label: "Add game: name", value: newName, onChange: (e) => setNewName(e.target.value) }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.TextField, { label: "Product code (for example fenris)", value: newCode, onChange: (e) => setNewCode(e.target.value) }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.TextField, { label: "Program name (for example Diablo IV.exe)", value: newProc, onChange: (e) => setNewProc(e.target.value) }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { layout: "below", onClick: () => run(async () => {
                                const err = await addGame(newName, newCode, newProc);
                                if (!err) {
                                    setNewName("");
                                    setNewCode("");
                                    setNewProc("");
                                }
                                return err;
                            }), children: "Add game" }) }), SP_JSX.jsx(DFL.PanelSectionRow, { children: SP_JSX.jsx(DFL.ButtonItem, { layout: "below", description: "Saves bnet-sample.zip in your home folder to send to the builder", onClick: () => run(saveSample), children: "Save sample for builder" }) })] })] }));
}
var index = definePlugin(() => ({
    name: "Battle.net Helper",
    titleView: SP_JSX.jsx("div", { className: DFL.staticClasses.Title, children: "Battle.net Helper" }),
    content: SP_JSX.jsx(Content, {}),
    icon: SP_JSX.jsx(FaGamepad, {}),
    onDismount() { },
}));

export { index as default };
//# sourceMappingURL=index.js.map
