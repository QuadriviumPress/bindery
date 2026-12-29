// MyST 1.15 respects no-pdf in Typst, but its Word renderer keeps the
// navigation links to other pages, which do not exist in a standalone DOCX.
export default {
  name: 'Reader navigation',
  transforms: [{
    name: 'omit-web-links-in-word',
    stage: 'project',
    plugin: () => tree => {
      if (process.argv.includes('--docx')) {
        tree.children = tree.children.filter(
          node => node.type !== 'block' || !node.data?.tags?.includes('no-docx')
        );
      }
    }
  }]
};
