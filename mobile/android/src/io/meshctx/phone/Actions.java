package io.meshctx.phone;

import android.app.Activity;
import android.content.pm.PackageManager;
import android.content.*;
import android.net.Uri;
import android.provider.*;
import java.util.*;

final class Actions {
    static final LinkedHashMap<String,String[]> apps=new LinkedHashMap<>();
    static {
        apps.put("wechat",new String[]{"com.tencent.mm"});
        apps.put("wecom",new String[]{"com.tencent.wework"});
        apps.put("feishu",new String[]{"com.ss.android.lark"});
        apps.put("telegram",new String[]{"org.telegram.messenger","org.telegram.messenger.web"});
    }

    interface Resolver {
        Intent launch(String pkg);
        boolean supports(Intent intent);
    }

    static Intent request(Activity activity,String op,String text) {
        PackageManager pm=activity.getPackageManager();
        return resolve(new Resolver(){
            public Intent launch(String pkg) {return pm.getLaunchIntentForPackage(pkg);}
            public boolean supports(Intent intent) {return intent.resolveActivity(pm)!=null;}
        },op,text);
    }

    static Intent resolve(Resolver resolver,String op,String text) {
        if("map".equals(op)) return new Intent(Intent.ACTION_VIEW, Uri.parse("geo:0,0?q="+Uri.encode(text)));
        if("calendar".equals(op)) return new Intent(Intent.ACTION_INSERT, CalendarContract.Events.CONTENT_URI)
                .putExtra(CalendarContract.Events.TITLE,text);
        if("camera".equals(op)) return new Intent(MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA);
        if("dial".equals(op) && text.matches("[+]?[0-9 ()-]{3,30}") && text.replaceAll("[^0-9]","").length()>=3)
            return new Intent(Intent.ACTION_DIAL, Uri.fromParts("tel",text.replaceAll("[ ()-]",""),null));
        for (String name:apps.keySet()) {
            if(!op.equals("open_"+name) && !op.equals("share_"+name)) continue;
            for (String pkg:apps.get(name)){
                Intent i=op.startsWith("open_") ? resolver.launch(pkg)
                    : new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT,text).setPackage(pkg);
                if(i!=null && resolver.supports(i)) return i;
            }
        }
        throw new ActivityNotFoundException();
    }
    private Actions(){}
}
