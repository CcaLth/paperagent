"""One app-specific generic password in the login Keychain, only on explicit user action."""
import ctypes as c

SERVICE=b'local.paperagent.mac.v4.deepseek'
ACCOUNT=b'PaperAgent4'
MISSING=-25300

def access(action,value=''):
    sec=c.CDLL('/System/Library/Frameworks/Security.framework/Security')
    cf=c.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
    handle=c.c_void_p()
    data=c.c_void_p()
    length=c.c_uint32()
    params=(None,len(SERVICE),SERVICE,len(ACCOUNT),ACCOUNT)
    code=sec.SecKeychainFindGenericPassword(*params,c.byref(length),c.byref(data),c.byref(handle))
    try:
        if action=='load':
            if code==MISSING:raise ValueError('钥匙串中没有保存的 Paper Agent 密钥')
            if code==0:return c.string_at(data,length.value).decode('ascii')
        elif action=='forget':
            if code==MISSING:return
            if code==0:code=sec.SecKeychainItemDelete(handle)
        elif action=='save':
            raw=value.encode('ascii')
            if code==MISSING:code=sec.SecKeychainAddGenericPassword(*params,len(raw),raw,None)
            elif code==0:code=sec.SecKeychainItemModifyAttributesAndData(handle,None,len(raw),raw)
        if code:raise ValueError('钥匙串操作未完成，请检查 macOS 的授权提示。')
    finally:
        if data:sec.SecKeychainItemFreeContent(None,data)
        if handle:cf.CFRelease(handle)
