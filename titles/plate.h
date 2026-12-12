#import <Foundation/Foundation.h>
#import <CoreText/CoreText.h>
#import <CoreGraphics/CoreGraphics.h>
#include <vector>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <string>
#include <dispatch/dispatch.h>
using namespace std;
constexpr int W=3760,H=1600,N=W*H;
using Byte=uint8_t;
using Mask=vector<Byte>;
struct Plate{
  Mask gray=Mask(N);
  CGContextRef g;
  Plate(){
    CGColorSpaceRef s=CGColorSpaceCreateDeviceGray();
    g=CGBitmapContextCreate(gray.data(),W,H,8,W,s,kCGImageAlphaNone);
    CGColorSpaceRelease(s);
    CGContextSetGrayFillColor(g,1,1);
    CGContextSetGrayStrokeColor(g,1,1);
    CGContextSetShouldSmoothFonts(g,false);
    CGContextSetShouldAntialias(g,true);
  }
  ~Plate(){CGContextRelease(g);}
  void text(NSString *str,NSString *ps,double sz,double x,double top,double spacing=0,double anchor=0,double tilt=0,double scaleX=1,double scaleY=1,bool cap=false){
    auto font=CTFontCreateWithName((__bridge CFStringRef)ps,sz,nullptr);
    NSString *found=CFBridgingRelease(CTFontCopyPostScriptName(font));
    if (![found isEqualToString:ps])fprintf(stderr,"Requested %s, resolved %s\n",ps.UTF8String,found.UTF8String);
    NSDictionary *att=@{(__bridge NSString *)kCTFontAttributeName:(__bridge id)font, (__bridge NSString *)kCTKernAttributeName:@(spacing),(__bridge NSString *)kCTForegroundColorFromContextAttributeName:@YES};
    NSAttributedString *s=[[NSAttributedString alloc] initWithString:str attributes:att];
    auto line=CTLineCreateWithAttributedString((__bridge CFAttributedStringRef)s);
    CGRect box=CTLineGetBoundsWithOptions(line,kCTLineBoundsUseGlyphPathBounds);
    double shiftX=-box.origin.x-anchor*box.size.width;
    double shiftY=cap?0:-CGRectGetMaxY(box);
    CGContextSaveGState(g);CGContextTranslateCTM(g,x,H-top);CGContextRotateCTM(g,tilt);CGContextScaleCTM(g,scaleX,scaleY);
    CGContextSetTextMatrix(g,CGAffineTransformIdentity);CGContextSetTextPosition(g,shiftX,shiftY);
    CTLineDraw(line,g);CGContextRestoreGState(g);CFRelease(line);CFRelease(font);
    if(getenv("LAYOUT"))fprintf(stderr,"%s %s: %.0f at x=%.0f end=%.0f h=%.0f\n",ps.UTF8String,str.UTF8String,box.size.width*scaleX,x,x+(1-anchor)*box.size.width*scaleX,box.size.height*scaleY);
  }
  void rect(float a,float b,float w,float h){CGContextFillRect(g,CGRectMake(a,H-b-h,w,h));}
  void dot(float a,float b,float r){CGContextFillEllipseInRect(g,CGRectMake(a-r,H-b-r,2*r,2*r));}
  void path(CGPoint p,CGPoint a,CGPoint b,CGPoint q,float w){
    CGContextBeginPath(g);CGContextMoveToPoint(g,p.x,H-p.y);
    CGContextAddCurveToPoint(g,a.x,H-a.y,b.x,H-b.y,q.x,H-q.y);
    CGContextSetLineWidth(g,w);CGContextSetLineCap(g,kCGLineCapRound);CGContextStrokePath(g);
  }
};
