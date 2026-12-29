export function siteRoot( base = process.env.BASE_URL || '/' ) {
  return base === '/' ? '' : `/${ base.replace( /^\/+|\/+$/g, '' ) }`;
}

export const aspectFor = kind => aspect =>
  `${ kind }-aspect-${ String( aspect ).trim().replace( /[:\s]+/g, 'x' ) }`;

export const MINOR_WORDS = new Set( [ 'a', 'an', 'and', 'as', 'at', 'by', 'for', 'in', 'of', 'on', 'or', 'the', 'to', 'vs' ] );

export function humanize( id ) {
  const words = String( id )
    .replace( /^ch\d{2}[-_]/, '' )
    .replace( /[-_]+/g, ' ' )
    .trim()
    .split( ' ' );
  return words
    .map( ( word, index ) => {
      if ( index > 0 && MINOR_WORDS.has( word.toLowerCase() ) ) {
        return word.toLowerCase();
      }
      return word.charAt( 0 ).toUpperCase() + word.slice( 1 );
    } )
    .join( ' ' );
}

export const errorFor = ( kind, label ) => ( message, vfile ) => {
  if ( vfile && typeof vfile.message === 'function' ) {
    const reported = vfile.message( message );
    reported.fatal = false;
    reported.source = `plugins/${ kind }.mjs`;
  }
  return [ {
    type: 'paragraph',
    children: [ { type: 'strong', children: [ { type: 'text', value: `${ label } error: ${ message }` } ] } ]
  } ];
};
