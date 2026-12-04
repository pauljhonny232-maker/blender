import subprocess, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
libs = {
    "libXfixes.so.3": ["XFixesHideCursor", "XFixesShowCursor"],
    "libXi.so.6": ["XCloseDevice", "XFreeDeviceList", "XFreeDeviceState", "XGetExtensionVersion",
                   "XListInputDevices", "XOpenDevice", "XQueryDeviceState", "XSelectExtensionEvent",
                   "_XiGetDevicePresenceNotifyEvent"],
    "libGL.so.1": ["glFinish", "glXChooseFBConfig", "glXCreateContext", "glXCreateNewContext",
                   "glXCreateWindow", "glXDestroyContext", "glXGetCurrentContext", "glXGetCurrentDisplay",
                   "glXGetCurrentDrawable", "glXGetProcAddress", "glXGetProcAddressARB",
                   "glXGetVisualFromFBConfig", "glXMakeContextCurrent", "glXMakeCurrent",
                   "glXQueryContext", "glXSwapBuffers"],
    "libxkbcommon.so.0": ["xkb_compose_state_feed", "xkb_compose_state_get_status", "xkb_compose_state_get_utf8",
                          "xkb_compose_state_new", "xkb_compose_state_reset", "xkb_compose_state_unref",
                          "xkb_compose_table_new_from_locale", "xkb_compose_table_unref", "xkb_context_new",
                          "xkb_context_unref", "xkb_keymap_key_repeats", "xkb_keymap_mod_get_index",
                          "xkb_keymap_new_from_string", "xkb_keymap_unref", "xkb_state_get_keymap",
                          "xkb_state_key_get_one_sym", "xkb_state_key_get_utf8", "xkb_state_new",
                          "xkb_state_serialize_mods", "xkb_state_unref", "xkb_state_update_mask"],
}
empty = ["libXrender.so.1", "libSM.so.6", "libICE.so.6"]
for soname, syms in libs.items():
    c = "stub_%s.c" % soname
    with open(c, "w") as f:
        f.write("long __stub_ret = 0;\n")
        for s in syms:
            f.write("void %s(void) { }\n" % s)
    cmd = ["gcc", "-shared", "-fPIC", "-O0", "-Wl,-soname," + soname, c, "-o", soname]
    if soname == "libxkbcommon.so.0":
        mapname = "xkb.map"
        with open(mapname, "w") as f:
            f.write("V_0.5.0 {\n  global:\n")
            for s in syms:
                f.write("    %s;\n" % s)
            f.write("  local: *;\n};\n")
        cmd += ["-Wl,--version-script," + mapname]
    subprocess.check_call(cmd)
    print("built", soname)
for soname in empty:
    c = "stub_%s.c" % soname
    with open(c, "w") as f:
        f.write("long __stub_empty = 0;\n")
    subprocess.check_call(["gcc", "-shared", "-fPIC", "-Wl,-soname," + soname, c, "-o", soname])
    print("built", soname)
