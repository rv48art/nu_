// SPDX-License-Identifier: GPL-3.0-or-later
// First use of a new, checked Android Emulator profile only. No location,
// account, permission grant, phone data or physical device access is needed.
using System;
using System.IO;
using System.Text.RegularExpressions;
using System.Linq;

namespace NuPhone {
 internal sealed partial class Phone {
    private const string Browser="org.mozilla.firefox";
    private const string Precise="android.permission.ACCESS_FINE_LOCATION";
    private const string Approx="android.permission.ACCESS_COARSE_LOCATION";
    private string FirstRun {get{return Path.Combine(folder,Name+".initial");}}
    private static readonly string[] DefaultLocationFlags={"GRANTED_BY_DEFAULT","USER_SENSITIVE_WHEN_GRANTED","USER_SENSITIVE_WHEN_DENIED"};
    private string PrivacyDecision(bool fresh,bool original,bool eligible,bool granted,bool byDefault) {
        int position=(fresh?16:0)+(original?8:0)+(eligible?4:0)+(granted?2:0)+(byDefault?1:0);
        Require(manifest.browserPolicy!=null && manifest.browserPolicy.Length==32,"The browser policy is incomplete.");
        string decision=manifest.browserPolicy[position];
        Require(new[]{"ask","off","leave"}.Contains(decision),"Unknown browser policy.");
        return decision;
    }
    private sealed class Permission {
        public bool granted;
        public bool eligible;
        public bool byDefault;
    }
    private static Permission PermissionStatus(string dump,string name) {
        Require(name==Precise||name==Approx,"Unknown permission.");
        var pattern=new Regex(@"(?m)^[ \t]*"+Regex.Escape(name)+@": granted=(true|false), flags=\[([ A-Z_|0-9]*)\][ \t]*\r?$");
        var matches=pattern.Matches(dump);
        if(matches.Count!=1)return null;
        var line=matches[0];
        var flags=line.Groups[2].Value.Split('|').Select(x=>x.Trim()).Where(x=>x!="").ToArray();
        return new Permission{granted=line.Groups[1].Value=="true",eligible=flags.All(f=>DefaultLocationFlags.Contains(f)),
            byDefault=flags.Contains("GRANTED_BY_DEFAULT")};
    }
    private string BrowserDump() {
        return A("shell dumpsys package "+Browser,60000);
    }
    private bool OriginalBrowser() {
        return manifest.apps.Contains(Browser)&&A("shell pm path --user 0 "+Browser,45000)=="package:/product/app/Nu_org_mozilla_firefox/Nu_org_mozilla_firefox.apk";
    }
    private void BrowserDefaults(){
        if(!File.Exists(FirstRun))return;
        Ordinary(FirstRun,-1);
        Require(File.ReadAllText(FirstRun)==manifest.digest+"\n"+Name+"\n","Check the virtual phone setup record.");
        Ready();
        if(!OriginalBrowser()){Tell("Browser setup   ·   Keeping the existing app settings",94);return;}
        string before=BrowserDump();
        var a=PermissionStatus(before,Precise);
        var b=PermissionStatus(before,Approx);
        if(a==null||b==null){Tell("Review Firefox location in Android settings.",94);return;}
        // Both belong to one Android permission group. A user's choice on
        // either permission takes precedence over the fresh-profile policy.
        bool eligible=a.eligible&&b.eligible&&(!a.granted||a.byDefault)&&(!b.granted||b.byDefault);
        if(!eligible){Tell("Browser setup   ·   Keeping existing choices",94);return;}
        foreach(string name in new[]{Precise,Approx}) {
            Ready();
            Require(OriginalBrowser(),"Review the new browser in Android settings.");
            string current=BrowserDump();
            var perm=PermissionStatus(current,name);
            var pair=PermissionStatus(current,name==Precise?Approx:Precise);
            if(perm==null||pair==null||!perm.eligible||!pair.eligible){
                Tell("Review Firefox location in Android settings.",94);return;
            }
            if(PrivacyDecision(true,true,eligible,perm.granted,perm.byDefault)=="ask"){
                Ready();
                string response=A("shell pm revoke --user 0 "+Browser+" "+name,65000);
                Require(String.IsNullOrWhiteSpace(response),"Check Firefox location under Android permissions.");
            }
        }
        Ready();
        string result=BrowserDump();
        a=PermissionStatus(result,Precise);b=PermissionStatus(result,Approx);
        Require(a!=null&&b!=null&&!a.granted&&!b.granted,"Review Firefox location in Android settings.");
        Tell("Firefox location off by default   ·   New phone",94);
    }
 }
}
