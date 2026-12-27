package io.meshctx.phone;

import android.app.*;
import android.content.*;
import android.os.Bundle;
import android.provider.*;
import org.json.JSONObject;
import java.util.Arrays;

/** Exercise the real Android Intent/URI classes without launching any app or sending anything. */
public final class IntentChecks extends Instrumentation {
    int count;
    void check(boolean ok) {
        if (!ok) throw new AssertionError("failed check " + (count + 1));
        count++;
    }
    static Actions.Resolver installed(String... packages) {
        return new Actions.Resolver() {
            public Intent launch(String pkg) {return new Intent(Intent.ACTION_MAIN).setPackage(pkg);}
            public boolean supports(Intent intent) {return Arrays.asList(packages).contains(intent.getPackage());}
        };
    }
    void reject(String action, String text) {
        try {
            Actions.resolve(installed("arbitrary.package"),action,text);
            throw new AssertionError(action);
        } catch (ActivityNotFoundException correct) { count++; }
    }
    void runChecks() throws Exception {
        String draft="草稿 ✓ https://example.invalid/?a=1&b=2";
        String[][] cases={{"wechat","com.tencent.mm"},{"wecom","com.tencent.wework"},
            {"feishu","com.ss.android.lark"},{"telegram","org.telegram.messenger"},
            {"telegram","org.telegram.messenger.web"}};
        for (String[] row:cases) {
            String name=row[0], pkg=row[1];
            Actions.Resolver available=installed(pkg);
            Intent open=Actions.resolve(available,"open_"+name,draft);
            check(Intent.ACTION_MAIN.equals(open.getAction()) && pkg.equals(open.getPackage()));
            check(open.getExtras()==null);
            Intent share=Actions.resolve(available,"share_"+name,draft);
            check(Intent.ACTION_SEND.equals(share.getAction()) && pkg.equals(share.getPackage()));
            check("text/plain".equals(share.getType()) && draft.equals(share.getStringExtra(Intent.EXTRA_TEXT)));
            check(share.getData()==null && share.getExtras().size()==1);
            reject("share_"+name,draft);
            reject("open_"+name,draft);
        }
        reject("open_arbitrary.package",draft);
        reject("dial","*123#");
        reject("dial","tel:123456");
        reject("dial","555;123");
        reject("run",draft);
        Intent dial=Actions.resolve(installed(),"dial","+1 (555) 0100");
        check(Intent.ACTION_DIAL.equals(dial.getAction()));
        check("+15550100".equals(dial.getData().getSchemeSpecificPart()));
        Intent map=Actions.resolve(installed(),"map","O&C #2");
        check("geo:0,0?q=O%26C%20%232".equals(map.getDataString()));
        Intent calendar=Actions.resolve(installed(),"calendar",draft);
        check(Intent.ACTION_INSERT.equals(calendar.getAction()));
        check(CalendarContract.Events.CONTENT_URI.equals(calendar.getData()));
        check(draft.equals(calendar.getStringExtra(CalendarContract.Events.TITLE)));
        check(MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA.equals(Actions.resolve(installed(),"camera","").getAction()));
        String hex="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
        JSONObject ticket=new JSONObject().put("host","192.168.1.2").put("port",39443).put("v",1)
                .put("pin",hex+hex).put("code",hex+"12345678901");
        check(Link.parse(ticket.toString()).getInt("port")==39443);
        for(String host:new String[]{"example.invalid","0.0.0.0","8.8.8.8","127.0.0.2","192.168.00.01","10.1.2.256"}){
            try {Link.parse(ticket.put("host",host).toString());throw new AssertionError(host);}
            catch(java.io.IOException expected){count++;}
        }
    }
    @Override public void onCreate(Bundle args){super.onCreate(args);start();}
    @Override public void onStart(){
        Bundle report=new Bundle();
        try {
            runChecks();
            report.putString("summary","PHONE_CHECKS_OK "+count);
            finish(Activity.RESULT_OK,report);
        } catch(Throwable failure) {
            report.putString("summary",failure.toString());
            finish(Activity.RESULT_CANCELED,report);
        }
    }
}
