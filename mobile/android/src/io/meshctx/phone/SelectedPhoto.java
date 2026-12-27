package io.meshctx.phone;

import android.content.Context;
import android.content.Intent;
import android.content.ClipData;
import android.graphics.*;
import android.net.Uri;
import android.util.Base64;
import java.io.*;

/** One document selected in the system picker. Never collect a live screen or EXIF. */
final class SelectedPhoto {
    final Bitmap preview;
    final String jpeg;
    private SelectedPhoto(byte[] data){
        preview=BitmapFactory.decodeByteArray(data,0,data.length);
        jpeg=Base64.encodeToString(data,Base64.NO_WRAP);
    }
    static Uri sharedUri(Intent source)throws IOException{
        if(!Intent.ACTION_SEND.equals(source.getAction()) || source.getType()==null
                || !source.getType().startsWith("image/")
                || (source.getFlags() & Intent.FLAG_GRANT_READ_URI_PERMISSION)==0)
            throw new IOException("expected one shared image");
        ClipData clip=source.getClipData();
        if(clip!=null && clip.getItemCount()!=1)throw new IOException("multiple items");
        Uri grant=clip==null?null:clip.getItemAt(0).getUri();
        Object stream=source.getParcelableExtra(Intent.EXTRA_STREAM);
        if(stream!=null && !(stream instanceof Uri))throw new IOException("not an image");
        Uri uri=stream==null?grant:(Uri)stream;
        if(uri==null || !"content".equals(uri.getScheme()) || uri.getAuthority()==null
                || uri.getAuthority().isEmpty() || uri.getUserInfo()!=null
                || (grant!=null && !grant.equals(uri)))throw new IOException("invalid shared image");
        return uri;
    }

    static SelectedPhoto fromShare(Context context, Intent source)throws Exception{
        Uri uri=sharedUri(source);
        if(context.checkUriPermission(uri,android.os.Process.myPid(),android.os.Process.myUid(),
                Intent.FLAG_GRANT_READ_URI_PERMISSION)!=android.content.pm.PackageManager.PERMISSION_GRANTED)
            throw new IOException("read permission missing");
        String type=context.getContentResolver().getType(uri);
        if(type==null || !type.startsWith("image/"))throw new IOException("not an image");
        return read(context,uri);
    }
    static SelectedPhoto read(Context context,Uri uri)throws Exception{
        if(uri==null || !"content".equals(uri.getScheme()))throw new IOException();
        BitmapFactory.Options opt=new BitmapFactory.Options();
        opt.inJustDecodeBounds=true;
        try(InputStream in=context.getContentResolver().openInputStream(uri)){
            BitmapFactory.decodeStream(in,null,opt);
        }
        int longest=Math.max(opt.outWidth,opt.outHeight);
        if(Math.min(opt.outWidth,opt.outHeight)<8 || longest>32000)throw new IOException();
        opt.inSampleSize=1;
        while(longest/opt.inSampleSize>2000)opt.inSampleSize*=2;
        opt.inJustDecodeBounds=false;
        Bitmap b;
        try(InputStream in=context.getContentResolver().openInputStream(uri)){
            b=BitmapFactory.decodeStream(in,null,opt);
        }
        if(b==null)throw new IOException();
        try{
            longest=Math.max(b.getWidth(),b.getHeight());
            if(longest>1500){
                float scale=1500f/longest;
                Bitmap resized=Bitmap.createScaledBitmap(b,Math.round(b.getWidth()*scale),Math.round(b.getHeight()*scale),true);
                if(resized!=b)b.recycle();
                b=resized;
            }
            if(Math.min(b.getWidth(),b.getHeight())<8)throw new IOException();
            for(int quality:new int[]{87,74,55,38}){
                ByteArrayOutputStream out=new ByteArrayOutputStream();
                if(b.compress(Bitmap.CompressFormat.JPEG,quality,out) && out.size()<=320000)
                    return new SelectedPhoto(out.toByteArray());
            }
            throw new IOException();
        }finally{b.recycle();}
    }
}
