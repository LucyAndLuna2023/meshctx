package io.meshctx.phone;

import android.content.Context;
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
