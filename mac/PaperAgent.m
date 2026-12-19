#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>

@interface PaperApp : NSObject <NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate>
@property(strong) NSWindow *window;
@property(strong) WKWebView *web;
@property(strong) NSTextField *status;
@property(strong) NSTask *task;
@property(strong) NSURL *home;
@property(copy) NSString *root;
@property(strong) NSFileHandle *log;
@property BOOL starting;
@end

@implementation PaperApp
- (void)applicationDidFinishLaunching:(NSNotification *)note {
    self.home=[NSURL URLWithString:@"http://127.0.0.1:8768/"];
    NSMenu *menu=[[NSMenu alloc]init];
    NSMenuItem *app=[menu addItemWithTitle:@"Paper Agent" action:nil keyEquivalent:@""];
    NSMenu *a=[[NSMenu alloc]init];
    [a addItemWithTitle:@"在浏览器中打开" action:@selector(openBrowser:) keyEquivalent:@"o"];
    [a addItemWithTitle:@"显示数据文件夹" action:@selector(folder:) keyEquivalent:@"d"];
    [a addItemWithTitle:@"重新载入" action:@selector(reload:) keyEquivalent:@"r"];
    [a addItem:[NSMenuItem separatorItem]];
    [a addItemWithTitle:@"隐藏 Paper Agent" action:@selector(hide:) keyEquivalent:@"h"];
    [a addItemWithTitle:@"退出 Paper Agent" action:@selector(terminate:) keyEquivalent:@"q"];
    app.submenu=a;
    NSMenuItem *edit=[menu addItemWithTitle:@"编辑" action:nil keyEquivalent:@""];
    NSMenu *e=[[NSMenu alloc]initWithTitle:@"编辑"];
    [e addItemWithTitle:@"撤销" action:@selector(undo:) keyEquivalent:@"z"];
    [e addItemWithTitle:@"剪切" action:@selector(cut:) keyEquivalent:@"x"];
    [e addItemWithTitle:@"拷贝" action:@selector(copy:) keyEquivalent:@"c"];
    [e addItemWithTitle:@"粘贴" action:@selector(paste:) keyEquivalent:@"v"];
    [e addItemWithTitle:@"全选" action:@selector(selectAll:) keyEquivalent:@"a"];
    edit.submenu=e;
    NSMenuItem *view=[menu addItemWithTitle:@"窗口" action:nil keyEquivalent:@""];
    NSMenu *w=[[NSMenu alloc]initWithTitle:@"窗口"];
    [w addItemWithTitle:@"返回" action:@selector(back:) keyEquivalent:@"["];
    [w addItemWithTitle:@"前进" action:@selector(forward:) keyEquivalent:@"]"];
    [w addItemWithTitle:@"最小化" action:@selector(performMiniaturize:) keyEquivalent:@"m"];
    [w addItemWithTitle:@"关闭窗口" action:@selector(performClose:) keyEquivalent:@"w"];
    view.submenu=w;NSApp.mainMenu=menu;
    NSRect screen=NSScreen.mainScreen.visibleFrame;
    NSRect rect=NSMakeRect(0,0,MIN(1260,screen.size.width*.91),MIN(870,screen.size.height*.9));
    self.window=[[NSWindow alloc]initWithContentRect:rect styleMask:NSWindowStyleMaskTitled|NSWindowStyleMaskClosable|NSWindowStyleMaskResizable|NSWindowStyleMaskMiniaturizable backing:NSBackingStoreBuffered defer:NO];
    self.window.title=@"Paper Agent 4.0";
    self.window.releasedWhenClosed=NO;
    self.window.minSize=NSMakeSize(770,580);
    [self.window center];
    self.web=[[WKWebView alloc]initWithFrame:rect];
    self.web.navigationDelegate=self; self.web.UIDelegate=self;
    self.web.allowsBackForwardNavigationGestures=YES;
    self.window.contentView=self.web;
    self.status=[NSTextField labelWithString:@"正在启动 Paper Agent…"];
    self.status.frame=NSMakeRect(0,rect.size.height/2,rect.size.width,42);
    self.status.alignment=NSTextAlignmentCenter;
    self.status.autoresizingMask=NSViewWidthSizable|NSViewMinYMargin|NSViewMaxYMargin;
    [self.web addSubview:self.status];
    [self.window makeKeyAndOrderFront:nil]; [NSApp activateIgnoringOtherApps:YES];
    NSString *parent=NSBundle.mainBundle.bundlePath.stringByDeletingLastPathComponent;
    NSString *adjacent=[parent stringByAppendingPathComponent:@"PaperAgent4"];
    NSString *original=@"__WORKSPACE__";
    NSFileManager *fm=NSFileManager.defaultManager;
    if ([fm fileExistsAtPath:[adjacent stringByAppendingPathComponent:@"data/meta"]])self.root=adjacent;
    else if ([fm fileExistsAtPath:[original stringByAppendingPathComponent:@"data/meta"]]) self.root=original;
    else self.root=[NSHomeDirectory() stringByAppendingPathComponent:@"Library/Application Support/PaperAgent4"];
    [self start];
}
- (void)start {
    if(self.starting)return;
    self.starting=YES;
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{
        NSString *res=NSBundle.mainBundle.resourcePath;
        NSFileManager *fm=NSFileManager.defaultManager;
        NSString *data=[self.root stringByAppendingPathComponent:@"data"];
        [fm createDirectoryAtPath:data withIntermediateDirectories:YES attributes:nil error:NULL];
        for (NSString *name in @[@"e5",@"meta",@"pdf"]){
            NSString *dest=[data stringByAppendingPathComponent:name];
            if (![fm fileExistsAtPath:dest])[fm copyItemAtPath:[[res stringByAppendingPathComponent:@"seed"] stringByAppendingPathComponent:name] toPath:dest error:NULL];
        }
        for (int i=0;i<160;i++){
            NSURLRequest *req=[NSURLRequest requestWithURL:[NSURL URLWithString:@"api/version" relativeToURL:self.home] cachePolicy:NSURLRequestReloadIgnoringLocalCacheData timeoutInterval:.7];
            NSURLResponse *response=nil;
            NSData *b=[NSURLConnection sendSynchronousRequest:req returningResponse:&response error:NULL];
            id obj=b?[NSJSONSerialization JSONObjectWithData:b options:0 error:NULL]:nil;
            if([obj isKindOfClass:NSDictionary.class]&&[obj[@"app"] isEqual:@"Paper Agent"]&&[obj[@"version"] integerValue]>=3){
                dispatch_async(dispatch_get_main_queue(),^{
                    self.starting=NO; [self.status removeFromSuperview];
                    [self.web loadRequest:[NSURLRequest requestWithURL:self.home]];
                });return;
            }
            if(!i && response)break;
            if(!i && !self.task.running){
                self.task=[NSTask new];
                self.task.executableURL=[NSURL fileURLWithPath:[res stringByAppendingPathComponent:@"PaperService/PaperService"]];
                NSMutableDictionary *env=[NSProcessInfo.processInfo.environment mutableCopy];
                env[@"PAPER_DATA_ROOT"]=self.root; env[@"PAPER_OPEN"]=@"0";env[@"PAPER_PORT"]=@"8768";
                self.task.environment=env;
                NSString *path=[self.root stringByAppendingPathComponent:@"service.log"];
                [fm createFileAtPath:path contents:nil attributes:nil];self.log=[NSFileHandle fileHandleForWritingAtPath:path];
                self.task.standardError=self.log;self.task.standardOutput=self.log;
                if(![self.task launchAndReturnError:NULL])break;
            }
            if(self.task && !self.task.running)break;
            [NSThread sleepForTimeInterval:.25];
        }
        dispatch_async(dispatch_get_main_queue(),^{
            self.starting=NO; self.status.stringValue=@"启动未完成。请检查 8768 端口或数据目录的 service.log，再按 ⌘R。";
        });
    });
}
- (void)reload:(id)sender{if(self.web.URL)[self.web reload];else [self start];}
- (void)back:(id)sender{[self.web goBack];}
- (void)forward:(id)sender{[self.web goForward];}
- (void)folder:(id)sender{[NSWorkspace.sharedWorkspace openURL:[NSURL fileURLWithPath:self.root]];}
- (void)openBrowser:(id)sender{[NSWorkspace.sharedWorkspace openURL:self.web.URL?:self.home];}
- (BOOL)applicationShouldHandleReopen:(NSApplication*)app hasVisibleWindows:(BOOL)visible{[self.window makeKeyAndOrderFront:nil];return YES;}
- (void)applicationWillTerminate:(NSNotification*)n{if(self.task.running)[self.task terminate];}
- (void)webView:(WKWebView*)web runOpenPanelWithParameters:(WKOpenPanelParameters*)p initiatedByFrame:(WKFrameInfo*)frame completionHandler:(void(^)(NSArray<NSURL*>*))reply{
    NSOpenPanel *panel=NSOpenPanel.openPanel;panel.allowsMultipleSelection=p.allowsMultipleSelection;panel.allowedFileTypes=@[@"pdf"];
    [panel beginSheetModalForWindow:self.window completionHandler:^(NSModalResponse r){reply(r==NSModalResponseOK?panel.URLs:nil);}];
}
- (void)webView:(WKWebView*)web decidePolicyForNavigationAction:(WKNavigationAction*)a decisionHandler:(void(^)(WKNavigationActionPolicy))reply{
    NSURL *url=a.request.URL;
    BOOL local=[url.host isEqualToString:@"127.0.0.1"]&&url.port.intValue==8768&&[url.scheme isEqual:@"http"];
    if(!local || !a.targetFrame){
        if([url.scheme isEqual:@"https"]||[url.scheme isEqual:@"http"])[NSWorkspace.sharedWorkspace openURL:url];
        reply(WKNavigationActionPolicyCancel);return;
    }
    reply(a.shouldPerformDownload?WKNavigationActionPolicyDownload:WKNavigationActionPolicyAllow);
}
- (void)webView:(WKWebView*)web navigationAction:(WKNavigationAction*)a didBecomeDownload:(WKDownload*)download{download.delegate=self;}
- (void)download:(WKDownload*)download decideDestinationUsingResponse:(NSURLResponse*)response suggestedFilename:(NSString*)name completionHandler:(void(^)(NSURL*))reply{
    NSSavePanel *panel=NSSavePanel.savePanel;panel.nameFieldStringValue=name;
    [panel beginSheetModalForWindow:self.window completionHandler:^(NSModalResponse result){reply(result==NSModalResponseOK?panel.URL:nil);}];
}
- (void)download:(WKDownload*)download didFailWithError:(NSError*)error resumeData:(NSData*)data{
    if(error.code!=NSURLErrorCancelled)[NSApp presentError:error];
}
@end
int main(int argc,const char **argv){@autoreleasepool{NSApplication *app=NSApplication.sharedApplication;PaperApp *delegate=[PaperApp new];app.delegate=delegate;[app run];}return 0;}
